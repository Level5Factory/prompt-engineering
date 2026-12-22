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
    at: 2026-12-22T14:55:22.155Z
sources:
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
  - id: openwiki-source-0db3414bef63808b90af2fcb
    resource: repo://tests/test_split.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T14:55:22.155Z" }
---

# Tests and merging

The rules for a change are in [AGENTS.md](../../AGENTS.md). This page says how the tests are built, where a change has to reach, and what happens to a pull request.

## Run the tests

Install with `pip install -e '.[test]'`, then run `python -m pytest -q`. It takes about half a minute.

## How the tests are built

- The fixture `project` in `tests/conftest.py` makes a project in a temporary folder, with a stand-in for the verifier. That is a real program, started like any other verifier. It keeps the last event that it was sent, so a test can look at it with `sent`. A few words set it off: it denies `rm -rf`, asks about `deploy`, warns about `maybe`, and fails at `crash`, `sleep` and `babble`.
- Splitting is tried on 200 made-up files at four limits each. No line may be changed or be in two prompts, and none may be lost, unless its words are in a title. That is meant for headings, but the test would also accept another line that is lost that way.
- The guides are tested too. Every block of settings in the README and in `docs/` has to load, and every example of a comment above a heading has to split. Every prompt of the starter guide that is for a context has to come in that context.
- The plugin's test runs the commands in `hooks/hooks.json` in a shell. The MCP test talks to the server with the official client, and is skipped if the `mcp` package is missing.

## Where a change has to reach

| New | Goes into | Tests |
| --- | --- | --- |
| Setting above a heading | In `context.py`: `Settings` with `over`, `read_settings`, and the reserved words in `NAME`. In `library.py`: the same name in `Prompt`, because split copies the settings by name, and `settings_digest`, `_OPTIONAL`, `dump` and `load_file`. `_settings` in `cli.py`, and the table in [docs/context.md](../../docs/context.md#2-say-what-each-section-is-for). If the verifier is told of it, also `purpose` in `library.py`, and the README. If the agent is to see it beside the text, also `render` in `choose.py`. If a change of it has to bring the text again, also `_same` in `session.py`, and `purpose` in any case, because `_same` sees only what that gives | `test_context.py` |
| Setting in `prompteng.toml` | `Config` and `_parse` in `config.py`, and the README | `test_session.py` |
| Event of [Claude Code](../components/ways-in.md#claude-code) | `hooks/hooks.json`, and `_respond` and `_answer` in `claude_code.py`. Without a branch in `_answer`, a `deny` holds nothing back. If the event shows that the agent works on, it joins those that call `arrived`. If it adds prompts, `wants` has to know it. If its answer has a new field, `_join` has to pass that on, or it is lost above several projects | `test_claude_code.py`, `test_plugin.py` |
| Field for the verifier | In `session.py`: `_ask` if every check has it, else the method of that check and whoever calls it, or `_entry` if each prompt has it. And the README | `test_session.py` |

A new item in `settings_digest` changes the digest of every prompt whose source has settings. Then `split --check` fails in each repository with such a source, until somebody splits again there. To avoid that, add the item only where it is set.

## What a pull request passes

Two workflows run on it.

`checks.yml` runs the tests with Python 3.11, the oldest that is promised. It also calls the shared checks of the organization, which include the tests with a current Python. They follow the main branch of their repository, so they can change without a commit here.

`review-and-merge.yml` names the checks that have to pass, has Claude review the change, and merges it if the review approves. [Its guide](https://github.com/Level5Factory/common-agent-infrastructure-operations/blob/main/docs/review-and-merge.md) says which changes do not merge by themselves, such as large ones. Here `pyproject.toml` is one of them. With an API key, the review does not take on a change that is too large for `max-tokens` in `review-and-merge.yml`, so keep pull requests small. OpenWiki's notes count too: about 1,000 characters for each range of lines that a statement in this wiki cites.

## Updating this wiki

An agent does it with OpenWiki. [The brief](../INSTRUCTIONS.md) says what to cover, and has the link to the steps.
