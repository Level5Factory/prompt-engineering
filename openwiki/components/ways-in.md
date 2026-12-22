---
id: components-ways-in
type: component
title: The ways in
description: How Claude Code, MCP and the command line each use a session, and what differs between them.
tags: [claude-code, mcp, cli, settings]
links:
  - rel: depends-on
    to: concepts-sessions-and-checks
verified:
  - by: openwiki/0.11.0
    at: 2026-12-22T14:55:22.155Z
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
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T14:55:22.155Z" }
---

# The ways in

All three use the same [`Session`](../concepts/sessions-and-checks.md). They differ in who calls them and in what they can enforce:

| | Claude Code | MCP | Command line |
| --- | --- | --- | --- |
| Who calls it | Claude Code, at each event | The agent, if it does | A person, a script or an agent |
| What is remembered | In a file, for each session and project | In the process, for each `agent` | In a file with `--session`, else nothing |
| A `deny` | Holds back a message or an action, and a response once | Is only told to the agent, beside the prompts and the message | Gives the exit code 1. `prepend` does not print the message then, except with `--json` |

## Claude Code

`prompteng hook` reads one event as JSON and answers in JSON. `hooks/hooks.json` runs it for six events:

| Event | What it does |
| --- | --- |
| `SessionStart` | Lists the prompts that a message has to bring in, and the values of each context. A new or cleared session begins anew, and a resumed one keeps what it had. After a compaction, what applies whatever the message says is given again at once |
| `UserPromptSubmit` | Puts the prompts beside the message, because a hook cannot change what was typed. A `deny` blocks the message. An `ask` does not: the agent is told to confirm it with the person first |
| `PreToolUse` | Holds the action for `ask` and `deny`. An `allow` makes no decision, so the usual permissions still apply |
| `PostToolUse`, `PostToolUseFailure` | Tell the agent what the verifier found. The action has run, so nothing is held back |
| `Stop` | Sends a response back for `ask` and `deny`. If the next one is not accepted either, the turn ends and the person is told. A `warn` goes to the person only |

**Size.** Claude Code replaces a text of more than 10,000 characters by a preview. So the hook gives at most 8,500 characters of prompts and 1,200 of findings, even if `budget` is larger. After a compaction, up to 1,500 of the 8,500 are kept for the list of prompts. So a prompt can be left out there that fits with a message.

**Faults.** An error in the hook is shown to the person, and the agent goes on. With `unavailable = "deny"` the step is held back instead, as if the verifier had denied it. At `SessionStart` nothing can be held back, and then only the agent is told of the error. That also works if `prompteng.toml` has a mistake: `config.py` then looks for that setting in the plain text, so that a mistake in another line does not turn `deny` into `allow`. A mistake in that line itself can. A `prompteng.toml` that cannot be opened does, and so does a fault before the projects are found. These are known faults.

**Above several projects.** A folder is a project if it has a `prompteng.toml`, or a `prompts/` folder that `split` wrote. Cloud sessions often start in a folder above several repositories. If that folder is no project itself, and none above it has a `prompteng.toml`, each project right below it answers for itself. The home folder is not searched.

- The projects that want the least room are served first, and what they leave goes to the others.
- No project knows whether a step concerns it, so each answers, and the strictest answer holds. If one blocks a message, none counts its prompts as given.
- Only the projects that were found when the session began take part, by the names of their folders. A repository that the agent fetches later could hold instructions that nobody chose. It takes part once `PROMPTENG_TRUST` names its own folder. To name the folder above is not enough for that. The list is a file beside those of the sessions, and `/clear` makes it anew with what is there by then. If it cannot be written, none is left out. But then the sessions can seldom be kept either, so each project fails at every `SessionStart` and every message, and gives no prompts.
- A verifier is a command from a repository. So here it runs only if `PROMPTENG_TRUST` names the project's folder or one above it. Until then the project verifies nothing. If its settings say `unavailable = "deny"`, every step of the session is denied.

**The plugin.** The plugin is a copy of this repository and runs its folder `src/`, without installing anything. `src/__main__.py` is the only file that has to run on a Python older than 3.11. There it says at each `SessionStart` that nothing is added or verified, and it is silent at every other event. Nothing is held back there, even with `unavailable = "deny"`, because the settings are read with `tomllib`, which came with 3.11. When the agent is told how to read a prompt, it gets the command that fits how the tool was started: from a copy, by `uvx` or installed.

## MCP

One process can serve an agent and its subagents, each under its own name in `agent`. It keeps nothing on disk.

The process cannot see when a new conversation begins. So every call gives the texts again, unless the agent says with `kept` that it still has them. `start` begins the session anew. A context name that the settings do not have is refused before that, so that such a slip forgets nothing. An unknown prompt id is refused only after it. In both cases the agent learns no more than that the call failed, and the reason is only on the server's standard error. That is a known fault.

## The command line

It ends with 0 if all is well, with 1 for `ask` or `deny` and for prompts that are out of date with `--check`, and with 2 for an error. `hook` is different: its answer says what happened, and the exit code is 0. Only a wrong option ends it with 2, such as `--config` after `hook` and not before it.

`show -c` with `--session` moves an agent to another stage or role between two messages. It prints what applies there and asks no verifier. `show ID` with `--session` puts that prompt in force.

## Settings

The command line and MCP use the nearest `prompteng.toml` from the current folder upwards. The hook begins at `CLAUDE_PROJECT_DIR`, or else at the `cwd` of the event. `--config` names another file or folder. Without a file the defaults hold, and `prompts/` in the folder is the library. The hook reads the settings at each event, and the MCP server only once, when it starts. An unknown setting is an error, and so is `unavailable = "deny"` without a command.
