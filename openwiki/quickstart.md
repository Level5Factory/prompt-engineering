---
id: quickstart
type: guide
title: Quickstart
description: What prompteng does with one message, where its parts are, and which page answers what.
tags: [overview]
links:
  - rel: references
    to: processes-splitting
  - rel: references
    to: concepts-choosing
  - rel: references
    to: concepts-sessions-and-checks
  - rel: references
    to: components-ways-in
  - rel: references
    to: processes-tests-and-merging
verified:
  - by: openwiki/0.11.0
    at: 2026-12-22T14:33:12.016Z
sources:
  - id: openwiki-source-0f561ca7c1792953aa94924f
    resource: repo://src/prompteng/choose.py
  - id: openwiki-source-56b4c6e672393cae11af4903
    resource: repo://src/prompteng/claude_code.py
  - id: openwiki-source-0473cb8370452d0a66546267
    resource: repo://src/prompteng/session.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T14:33:12.016Z" }
---

# Quickstart

prompteng cuts a long file of instructions into small prompts, and gives an agent those that apply with each message. It can also ask a verifier about the messages, the actions and the responses. The [README](../README.md) says how to use it. In `docs/` are guides to [use it in another repository](../docs/adopting.md) and to [write prompts for a stage, a role, a task or a situation](../docs/context.md). This wiki says how it works inside, for somebody who has to change it or find out why it did what it did.

## One message from end to end

1. Beforehand, `prompteng split` has cut the project's file of instructions into Markdown files, the prompts. They are committed with the project, and read again for every message.
2. A message comes in through a hook of Claude Code, the MCP server or the command line. Each of them hands it to a `Session`, which knows what this agent was given before. The command line needs `--session` for that.
3. The session works out the context, such as the agent's role, and chooses the prompts: what applies there whatever the message says, and what the words of the message bring in. An agent can also name prompts by id. These then take the place of what the words would bring in.
4. If the project has a verifier, the session asks it about the message, together with these prompts and those that are still in force from earlier. Without a verifier the step is allowed, and counts as not verified.
5. Unless the answer is `deny`, the prompts are now in force. The agent gets the texts that it does not have yet.
6. In Claude Code, the verifier is then asked about each action and about the response as well. Over MCP and on the command line, that takes a call of `verify`.

## Where things are

| Files in `src/prompteng/` | What they do | Page |
| --- | --- | --- |
| `split.py`, `library.py` | Cut a file into prompts, and write and read the files of the prompts | [Splitting a file](processes/splitting.md) |
| `choose.py`, `context.py` | Decide which prompts go with a message, and write the block that the agent reads | [How prompts are chosen](concepts/choosing.md) |
| `session.py`, `verifier.py` | Remember what the agent has, and ask the verifier | [Sessions and checks](concepts/sessions-and-checks.md) |
| `claude_code.py`, `mcp_server.py`, `cli.py`, `config.py` | Let an agent or a person in, and read the settings | [The ways in](components/ways-in.md) |

`hooks/`, `.claude-plugin/` and `src/__main__.py` make this repository a plugin for Claude Code. `examples/` holds an invented handbook and a starter guide, and the tests use both.

## Which page to read

- **A prompt is cut in the wrong place, or `split` refuses:** [Splitting a file](processes/splitting.md).
- **A prompt did not come, or one came that should not have:** [How prompts are chosen](concepts/choosing.md).
- **A prompt came twice, or a step was not verified:** [Sessions and checks](concepts/sessions-and-checks.md).
- **It happens only in Claude Code, over MCP, or above several repositories:** [The ways in](components/ways-in.md).
- **You want to change something:** [Tests and merging](processes/tests-and-merging.md), after the rules in [AGENTS.md](../AGENTS.md).
