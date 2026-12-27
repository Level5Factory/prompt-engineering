---
id: processes-tests-and-merging
type: process
title: Tests and merging
description: How the tests are built, where a new setting or event has to go, and what a pull request passes before it merges.
tags: [tests, ci, contributing]
links:
  - rel: references
    to: components-ways-in
verified:
  - by: openwiki/0.11.0
    at: 2026-12-22T23:55:13.312Z
sources:
  - id: openwiki-source-694ab71ada471b7df8d35d38
    resource: repo://.github/workflows/reading.yml
  - id: openwiki-source-4da3293eda4b985c138127a5
    resource: repo://.github/workflows/review-and-merge.yml
  - id: openwiki-source-56b4c6e672393cae11af4903
    resource: repo://src/prompteng/claude_code.py
  - id: openwiki-source-6a337467c611e1c588a6d4bb
    resource: repo://src/prompteng/context.py
  - id: openwiki-source-f4e9235c8431f74a3bdca61b
    resource: repo://src/prompteng/library.py
  - id: openwiki-source-0473cb8370452d0a66546267
    resource: repo://src/prompteng/session.py
  - id: openwiki-source-fce9125fd5f95e9127559bd7
    resource: repo://src/prompteng/split.py
  - id: openwiki-source-f0a6e7dc03522b2682f88655
    resource: repo://tests/conftest.py
  - id: openwiki-source-2dffbb461d1a171cb1adf142
    resource: repo://tests/test_context.py
  - id: openwiki-source-887ea151fae7d9a1342b690d
    resource: repo://tests/test_efficiency.py
  - id: openwiki-source-0db3414bef63808b90af2fcb
    resource: repo://tests/test_split.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T21:39:45.405Z" }
---

# Tests and merging

The rules for a change are in [AGENTS.md](../../AGENTS.md). This page says how the tests are built, where a change has to reach, and what happens to a pull request.

## Run the tests

Install with `pip install -e '.[test]'`, then run `python -m pytest -q`. It takes a few minutes, because many tests start the tool as a process of its own.

## How the tests are built

- The fixture `project` in `tests/conftest.py` makes a project in a temporary folder, with a stand-in for the verifier. That is a real program, started like any other verifier. It keeps the last event that it was sent, so a test can look at it with `sent`. A few words set it off: it denies `rm -rf`, asks about `deploy`, warns about `maybe`, and fails at `crash`, `sleep` and `babble`.
- Splitting is tried on 200 made-up files at four limits each. No line may be changed or be in two prompts, and none may be lost, unless its words are in a title. That is meant for headings, but the test would also accept another line that is lost that way.
- The guides are tested too. Every block of settings for `prompteng.toml` in the README and in `docs/` has to load, and every example of a comment above a heading has to split. Every prompt of the starter guide that is for a context has to come in that context.
- The plugin's test runs the commands in `hooks/hooks.json` in a shell. The MCP test talks to the server with the official client, and is skipped if the `mcp` package is missing.

## What it costs

What an agent reads costs tokens, so two files of tests watch over it:

- `test_efficiency.py` runs an invented session of eight messages, a compaction and two separate requests, and counts the characters that the tool adds. They use the starter guide in `examples/playbook/`, so a change of that guide moves the numbers too. `tests/efficiency.json` holds the numbers. The test fails when one of them changes by more than 2 percent and more than 10 characters, also for the better, and when the agent then misses a prompt that it needs. If the new numbers are right, `python tests/test_efficiency.py` writes them down, and the pull request says why they changed.
- `test_caching.py` checks that the [first two parts of the text](../concepts/choosing.md#the-block) are the same for every message in one context, as long as each is a request without a session, and that every session in a folder starts with the same list.

## Where a change has to reach

| New | Goes into | Tests |
| --- | --- | --- |
| Setting above a heading | In `context.py`: `Settings` with `over`, `read_settings`, and the reserved words in `NAME`. In `library.py`: the same name in `Prompt`, because split copies the settings by name, and `settings_digest`, `_OPTIONAL`, `dump` and `load_file`. `_settings` in `cli.py`, `purpose` in `library.py` if `list --json` and MCP are to show it, and the table in [docs/context.md](../../docs/context.md#2-say-what-each-section-is-for). If it decides whether a prompt comes, also `choose` in `choose.py`, `catalogue` in `claude_code.py`, and the list in [docs/prompts.md](../../docs/prompts.md#when-a-prompt-is-chosen). If a change of context can end the prompt by it, also `_applying` in `session.py`. If the agent is to see it beside the text, also `divide` in `choose.py`. If the verifier is told of it, also `purpose` in `library.py`, and [docs/verifier.md](../../docs/verifier.md#what-it-is-asked). If a change of it has to bring the text again, also `_same` in `session.py`, and `purpose` in any case, because `_same` sees only what that gives | `test_context.py` |
| Setting in `prompteng.toml` | `Config` and `_parse` in `config.py`, and [docs/settings.md](../../docs/settings.md). For `[context]` also [docs/context.md](../../docs/context.md), and for `[message]` [docs/adopting.md](../../docs/adopting.md) | `test_session.py`, `test_context.py`, `test_message.py` |
| Event of [Claude Code](../components/ways-in.md#claude-code) | `hooks/hooks.json`, and `_respond` and `_answer` in `claude_code.py`. Without a branch in `_answer`, a `deny` holds nothing back. If the event shows that the agent works on, it joins those that call `arrived`. If it brings prompts, `settle` and `answer` have to know if the agent is sure to get them. Above [several projects](../concepts/several-projects.md#one-answer), `wants`, `_turn_to` and `_join` may have to know it too | `test_claude_code.py`, `test_plugin.py` |
| Field for the verifier | In `session.py`: `_ask` if every check has it, else the method of that check and whoever calls it, or `_entry` if each prompt has it, and then `_same` too if a change of it has to bring the text again. In `_entry` a value with several parts is a list and never a tuple, because it is compared with what was read back from JSON. And [docs/verifier.md](../../docs/verifier.md#what-it-is-asked). The names are those of [agent-verifier's protocol](https://github.com/Level5Factory/agent-verifier/blob/main/docs/PROTOCOL.md) | `test_session.py` |
| Text that an agent reads | `divide` in `choose.py` for what comes with a message, `catalogue` in `claude_code.py` for the list at the start, and `_command` and `Session.__init__` in `session.py` for the commands in both. For MCP, the descriptions of the tools in `mcp_server.py` | `test_efficiency.py`, `test_caching.py`. Neither looks at MCP |

A new item in `settings_digest` changes the digest of every prompt whose source has settings. Then `split --check` fails in each repository with such a source, until somebody splits again there. To avoid that, add the item only where it is set. Write a new field into a prompt's file only where it is set too, because an older version of the tool refuses a field that it does not know, and then gives no prompts at all. The same happens in a project that already has a context with the name of a new setting, because `NAME` keeps that word free. The plugin, the CI and the command in a project's `AGENTS.md` can each run another version.

## What a pull request passes

Two workflows run on it.

`checks.yml` runs the tests with Python 3.11, the oldest that is promised. It also calls the shared checks of the organization, which include the tests with a current Python. They follow the main branch of their repository, so they can change without a commit here. The same is true of the workflow that `review-and-merge.yml` calls.

`review-and-merge.yml` names the checks that have to pass, has Claude review the change once it is marked ready, and merges it once the review approves and every check has passed. It sets nothing that would leave a change to a person because of its size or its files. Each push to a pull request that is ready starts a new review, so push once it is finished. If the workflow could not review a change, the change has not passed. [AGENTS.md](../../AGENTS.md) says how it is reviewed then, and how one is merged that was approved and is still open.

`reading.yml` does not run by itself. Whoever starts it by hand has Claude read the whole repository for faults, and for documents that do not fit the code.

## Updating this wiki

An agent does it with OpenWiki. [The brief](../INSTRUCTIONS.md) says what to cover, and has the link to the steps.
