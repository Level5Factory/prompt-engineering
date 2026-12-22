---
id: concepts-sessions-and-checks
type: concept
title: Sessions and checks
description: What a session remembers about an agent, when a prompt is given again, and how the verifier is asked and its answer read.
tags: [session, verifier, state]
links:
  - rel: depends-on
    to: concepts-choosing
  - rel: references
    to: level5factory-agent-verifier/concepts-design
verified:
  - by: openwiki/0.11.0
    at: 2026-12-22T14:47:58.842Z
sources:
  - id: openwiki-source-56b4c6e672393cae11af4903
    resource: repo://src/prompteng/claude_code.py
  - id: openwiki-source-69eba376af75057717f60ec8
    resource: repo://src/prompteng/mcp_server.py
  - id: openwiki-source-0473cb8370452d0a66546267
    resource: repo://src/prompteng/session.py
  - id: openwiki-source-f7be2a3d4c543839e57a160d
    resource: repo://src/prompteng/verifier.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T14:47:58.842Z" }
---

# Sessions and checks

A `Session` stands for one agent in one project. It keeps the context, the prompts that were [chosen](choosing.md) for the agent, and how often in a row the verifier has failed. Every [way in](../components/ways-in.md) uses it.

A session of Claude Code is not the same thing. If it runs above several projects, it has one `Session` for each. And its subagents share them, so what a subagent does is checked against the prompts of the agent that started it.

## Two questions about a prompt

**Is it in force?** That is what the verifier is told. A prompt stays in force for the whole session, because a later "yes, go ahead" must not lift the rule that made the agent ask. Only a prompt that is for a context ends with that context. If one came in although its context does not fit, by its id or by a `when` phrase, it ends at the next change of context, unless nothing in the new one speaks against it. A new prompt that did not fit into the block is not in force until it fits with a later message, or the agent asks for it by its id.

For a message, the verifier is told what would be in force if the message goes through. After a `deny` none of that happens. No new prompt is in force, and the context stays as it was. Only `--start`, or `start` over MCP, has cleared the session by then, and a `deny` does not bring it back.

**Does the agent still have its text?** That decides whether a prompt that applies to the message comes with its text again. It does, when:

- its text, its context, its `kind` or its `rule` has changed;
- the conversation was compacted, so that the agent has only a summary;
- ten messages have gone by since what applies was last given anew. The reason is that a person can rewind a conversation, and no hook tells of it. It is one count for the whole session. What is given right after a compaction counts as a message there, and so does `show -c` with `--session`;
- its text came with a message that may not have reached the agent;
- the agent asks for it by id, or calls over MCP without `kept`.

A text also comes twice if the hooks run twice, from the plugin and from `.claude/settings.json`, or if two projects of one session share a library.

Prompts in force are kept by id and digest together, because an id can pass to another text. The old text then stays in force beside the new one.

## A message that may be lost

A hook of Claude Code hands over the prompts before the agent sees the message. The person can still interrupt it, and another plugin can hold it back. So the hook calls `accept` with `sure=False` for a message. The prompts are in force at once, but the session does not yet count on the agent having their texts. The next action or response of the agent settles that (`arrived`). What a subagent does settles nothing, because it says nothing about the main agent.

If another message comes first, the texts are given again, as far as they apply to it. The new context stays, because the person did ask for it. The next message says again which prompts ended with this change and which came back.

Until then the verifier already goes by the new state. A prompt that the words of a lost message brought in stays in force, so there the verifier is at most too strict. But a prompt that ended with a lost change of context is no longer in force.

## What is on disk

In Claude Code, and on the command line with `--session`, a `Session` keeps a file of JSON lines in `~/.local/state/prompteng/`. The file's name is a hash of the session's name and the project's folder. Each process reads the file from the top and works out where things stand. The [README](../../README.md#what-is-stored) says what is stored.

Lines are only ever added. A line about prompts or the context says only what changed, so two hooks that run at the same moment do not undo each other there. The count of failures and the state of the last message are written whole, so there the last line wins. The file is deleted when a Claude Code session is new or was cleared, and by `--start` on the command line. At each `SessionStart` of Claude Code, files that were not used for 30 days are deleted too.

**To let a session remember something new**, give its line a branch in `Session.__init__`, with the same effect as the change itself. The lines are told apart by their keys there, and one with no known key is taken for a prompt. Without the branch, every later step of that session fails. If you add a key to a kind of line that exists already, read it with a default, because the files of running sessions do not have it. `forget` has to reset the new thing too.

## Asking the verifier

There are four checks: before a response, before and after an action, and after the response. The [README](../../README.md#the-verifier) has the form of the question and of the answer. The question is put together in `session.py`: in `_ask`, in the methods that call it, and in `_entry` for each prompt. The answer is read in `verifier.py`. The names of the fields are a proposal until agent-verifier has a protocol. [Its design](https://github.com/Level5Factory/agent-verifier/blob/main/openwiki/concepts/design.md) says what it plans.

The answer is read in this order:

1. The verifier has to start, and to end in time, and all that it writes has to be UTF-8, on standard error too. If not, that is no answer, even if it had printed a `deny`. That a `deny` can get lost this way is a known fault.
2. An `ask` or a `deny` holds, even with an exit code other than 0, or with findings that are not a list of objects.
3. With any other decision, an exit code other than 0 means no answer.
4. An output that is not one JSON object with one of the four decisions is no answer, even if a `deny` stands in it beside other text. An `allow` or a `warn` with findings in a wrong form is none either.
5. What is left is an `allow` or a `warn` that counts as verified.

If there is no answer, the setting `unavailable` decides between `allow` and `deny`, and the result says that it was not verified and why. Without a verifier the step is allowed, and the result says the same.

With `unavailable = "allow"`, a verifier that fails three times in a row is not asked again in this session. One good answer sets the count back, and so does each `SessionStart` of Claude Code, also after a compaction. With `"deny"` it is asked every time.

In Claude Code, a failure is told at the step where it happened. What lasts is not repeated at every step: that there is no verifier is said when the session starts, and that it is no longer asked is said at the end of each turn. Above several projects a verifier also needs [approval](../components/ways-in.md#claude-code).
