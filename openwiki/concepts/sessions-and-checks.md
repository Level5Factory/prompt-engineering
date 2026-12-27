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
    at: 2026-12-27T13:41:48.379Z
sources:
  - id: openwiki-source-56b4c6e672393cae11af4903
    resource: repo://src/prompteng/claude_code.py
  - id: openwiki-source-69eba376af75057717f60ec8
    resource: repo://src/prompteng/mcp_server.py
  - id: openwiki-source-0473cb8370452d0a66546267
    resource: repo://src/prompteng/session.py
  - id: openwiki-source-f7be2a3d4c543839e57a160d
    resource: repo://src/prompteng/verifier.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T21:39:45.405Z" }
---

# Sessions and checks

A `Session` stands for one agent in one project. It keeps the context, the prompts that were [chosen](choosing.md) for the agent, and how often in a row the verifier gave no answer. Every [way in](../components/ways-in.md) uses it.

A session of Claude Code is not the same thing. If it runs above [several projects](several-projects.md), it has one `Session` for each. And its subagents share them, so a subagent's actions are checked against the prompts of the agent that started it. Its task and its response are not checked as a message and a response, because `hooks.json` has no event for them. The verifier sees them at most as the input and the output of the tool that started it.

## Two questions about a prompt

**Is it in force?** That is what the verifier is told. A prompt stays in force for the whole session, because a later "yes, go ahead" must not lift the rule that made the agent ask. Only a prompt that is for a context ends with that context. If one came in although its context does not fit, by its id or by a `when` phrase, it ends at the next change of context, unless nothing in the new one speaks against it. A new prompt that did not fit into the block is not in force until it fits with a later message, or the agent asks for it by its id.

For a message, the verifier is told what would be in force if the message goes through. After a `deny` none of that happens. No new prompt is in force, and the context stays as it was. Only `--start`, or `start` over MCP, has cleared the session by then, and a `deny` does not bring it back.

**Does the agent still have its text?** That decides whether a prompt that applies to the message comes with its text again. It does, when:

- its text, its context, its `kind` or its `rule` has changed;
- the conversation was compacted, so that the agent has only a summary;
- ten messages have gone by, counted from the one that last gave everything anew. The reason is that a person can rewind a conversation, and no hook tells of it. It is one count for the whole session. A compaction sets it back to 0. What is given between two messages, such as by `show -c`, adds nothing to it, but once it is at ten that gives everything anew as well;
- its text came with a message that may not have reached the agent;
- the agent asks for it by id, or calls over MCP without `kept`.

If only the title of a prompt, its source or its lines there have changed, the verifier is told so from the next message on that the prompt applies to. With several projects, that is the next message about its project, or an action there after a message about another one. The text does not come again for that.

A text also comes twice if the hooks run twice, from the plugin and from `.claude/settings.json`, or if two projects of one session share a library.

Prompts in force are kept by id and digest together, because an id can pass to another text. The old text then stays in force beside the new one.

## A message that may be lost

A hook of Claude Code hands over the prompts before the agent sees the message. The person can still interrupt it, and another plugin can hold it back. So the hook calls `accept` with `sure=False` for a message. The prompts are in force at once, but the session does not yet count on the agent having their texts. The next action or response of the agent settles that (`arrived`). What a subagent does settles nothing, because it says nothing about the main agent.

If another message comes first, the texts are given again, as far as they apply to it. What had waited in one of [several projects](several-projects.md) and came with the lost message is kept too (`_waited`). It comes with the next message if that is about the same project, whatever else it says. If there is no room for it, it is only named. If that message is about another project, it waits again. A prompt for a context that has another value by then does not come, but one for a context that was ended and has no new value does. The context that the lost message gave stays, because the person did ask for it. The next message says again which prompts ended with this change and which came back. If one of those in force is not named with that message, it is still to be said after the agent has gone on (`_quiet`), because nothing has told the agent of it.

Until then the verifier already goes by the new state. A prompt that the words of a lost message brought in stays in force, so there the verifier is at most too strict. But a prompt that ended with a lost change of context is no longer in force.

## What is on disk

In Claude Code, and on the command line with `--session`, a `Session` keeps a file of JSON lines in `~/.local/state/prompteng/`. The file's name is a hash of the session's name and the project's folder. Each process reads the file from the top and works out where things stand. The [guide to the settings](../../docs/settings.md#what-is-stored) says what is stored.

Lines are only ever added. A line about prompts, the context or a failure says only what changed, so two hooks that run at the same moment do not undo each other there. The state of the last message and what still waits are written whole, so there the last line wins. A process can be stopped in the middle of a line. That line is passed over, and the next one starts on a line of its own. In Claude Code, `Workspace` keeps a second file, also for a session in one project. It says which projects take part, in which of them the agent works, which had a verifier, and which have not been told of a compaction. What has to be known while the settings of a project cannot be read belongs there, because no `Session` can be opened then.

The file of a `Session` is deleted when a Claude Code session is new or was cleared, and by `--start` on the command line. At the end of each `SessionStart` of Claude Code, files that were not used for 30 days are deleted too. By then the session has written to its own files, so one that is resumed after a longer time keeps them. There is a known fault: while the settings of a project cannot be read, its file is not deleted by a clear, and is lost at a resume after 30 days.

If a `Session` cannot write a line, that is an error. But what is noted around a check is passed over then (`_try_to_keep`), so that in a hook a full disk does not take the verifier's decision with it. The count of failures is noted this way. While it cannot be kept, a verifier that fails is asked at every step.

**To let a session remember something new**, give its line a branch in `Session.__init__`, with the same effect as the change itself. The lines are told apart by their keys there, and one with no known key is passed over. Without the branch, the next step has forgotten it, and nothing says so. If you add a key to a kind of line that exists already, read it with a default, because the files of running sessions do not have it. `forget` has to reset the new thing too.

## Asking the verifier

There are four checks: before a response, before and after an action, and after the response. [docs/verifier.md](../../docs/verifier.md#what-it-is-asked) has the form of the question and of the answer. The question is put together in `session.py`: in `_ask`, in the methods that call it, and in `_entry` for each prompt. The answer is read in `verifier.py`. Both follow version 1 of [agent-verifier's protocol](https://github.com/Level5Factory/agent-verifier/blob/main/docs/PROTOCOL.md). How agent-verifier comes to its answer is in [its own wiki](https://github.com/Level5Factory/agent-verifier/blob/main/openwiki/concepts/design.md).

The answer is read in this order:

1. An `ask` or a `deny` holds, whatever else is wrong: an exit code other than 0, findings in a wrong form, a log around the JSON, or a verifier that writes it out and then hangs. If there are several among other text, a `deny` goes before an `ask`.
2. A verifier that has no decision can say so, if it ends in time and its output is nothing but one JSON object. With the outcome `nothing` and the exit code 0 or 4, no check is set up for this step. The step is allowed and counts as not verified. But if the answer names checks that broke, there was a check after all, and the setting `unavailable` decides about the step. It also does with the outcome `unchecked`, whatever the exit code, by which the verifier says that it could not judge the step.
3. It counts as no answer if the verifier does not start or does not end in time, if its exit code is another one than 0 in a case that the points above do not name, if its output is not one JSON object with one of the four decisions, and if an `allow` or a `warn` has findings in a wrong form. Then `unavailable` decides too.
4. An `allow` beside checks that broke is an answer. But one of these checks might have held the step back, so `unavailable` decides about the step.
5. After an `allow` for which no check ran (`"ran": 0`), the step is allowed and counts as not verified, as after `nothing`.
6. What is left is an `allow` or a `warn` that counts as verified.

Where `unavailable` decides, it is between `allow` and `deny`, and the result says that the step was not verified and why. Without a verifier the step is allowed, and the result says the same. In Claude Code, `"deny"` can [hold it back all the same](../components/ways-in.md#when-deny-holds). An `ask` or a `warn` can name checks that broke too, in `errors`. They are told after the findings, as far as there is room, and with `"deny"` the step is denied.

With `unavailable = "allow"`, a verifier that gives no answer three times in a row is left alone until the next message. It is asked about that one, and if it fails again, it is left alone again. Each `SessionStart` of Claude Code sets the count back, also after a compaction. With `"deny"` the verifier is asked every time.

So `unavailable` can decide about a step although the verifier has answered. Only point 3 adds to the count, because a verifier that answers is at work. `nothing` and `unchecked` stand here for an answer as in point 2. `allow` and `warn` stand for one that comes in time, is nothing but one JSON object and has its findings in the right form. Any other `allow` or `warn` belongs in the last row:

| What the verifier says | Exit code | What happens to the step | The count |
| --- | --- | --- | --- |
| `deny`, or an `ask` without checks that broke | Any | The answer holds | Back to 0 |
| A `warn` without checks that broke, or an `allow` that counts as verified | 0 | The answer holds | Back to 0 |
| An `ask` beside checks that broke | Any | The answer holds, but with `unavailable = "deny"` the step is denied | Back to 0 |
| A `warn` beside checks that broke | 0 | The same | Back to 0 |
| `nothing` without checks that broke | 0 or 4 | Allowed, not verified | Back to 0 |
| An `allow` for which no check ran, and none broke | 0 | Allowed, not verified | Back to 0 |
| `unchecked` | Any | `unavailable` decides | Back to 0 |
| `nothing` beside checks that broke | 0 or 4 | `unavailable` decides | Back to 0 |
| An `allow` beside checks that broke | 0 | `unavailable` decides | Back to 0 |
| Anything else, which is no answer | Any | `unavailable` decides | One more |

A verifier that always says `unchecked` is asked at every step, also with `unavailable = "allow"`, and each step waits for its answer.

In Claude Code, a failure is told at the step where it happened. When the checks stop, the agent is asked to pass that on, because not every place where Claude Code runs shows its messages to the person. Only at the end of a turn it is not. What lasts is not repeated at every step: that there is no verifier is said when the session starts, and that it is left alone is said at the end of each turn. That no check is set up is said with the first step of each kind, and then not again before the session begins anew or is resumed (`first`). Above several projects the verifier of each project below also needs [approval](several-projects.md#whose-verifier-runs).
