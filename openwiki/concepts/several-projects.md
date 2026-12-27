---
id: concepts-several-projects
type: concept
title: Several projects in one session
description: Which projects take part when Claude Code runs in a folder above them, which of them give their prompts and when, and how one answer is made of theirs.
tags: [claude-code, workspace, verifier]
links:
  - rel: part-of
    to: components-ways-in
  - rel: depends-on
    to: concepts-sessions-and-checks
verified:
  - by: openwiki/0.11.0
    at: 2026-12-23T01:21:39.294Z
sources:
  - id: openwiki-source-56b4c6e672393cae11af4903
    resource: repo://src/prompteng/claude_code.py
  - id: openwiki-source-0473cb8370452d0a66546267
    resource: repo://src/prompteng/session.py
  - id: openwiki-source-4b949de210c3d3bf75b535d6
    resource: repo://src/prompteng/workspace.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T21:39:45.405Z" }
---

# Several projects in one session

Cloud sessions often start in a folder above several repositories. There the [hook of Claude Code](../components/ways-in.md#claude-code) answers for each project that it finds, and each has a [`Session`](sessions-and-checks.md) of its own. `workspace.py` finds the projects and keeps in which of them the agent works. `claude_code.py` decides by that whose prompts come, and makes one answer of all. MCP and the command line only ever serve one project.

## Which projects take part

A folder is a project if it has a `prompteng.toml`, or a `prompts/` folder that `split` wrote. If the session's own folder is one when the session begins, or a folder above it has a `prompteng.toml`, only that project counts. The session then stays with it, also while another branch takes its settings away. Otherwise it is each project right below the session's folder. The home folder is not searched.

Apart from the session's own folder, only the projects that were found when the session began take part. The names of their folders are kept in a list. A repository that the agent fetches later could hold instructions that nobody chose. It takes part once `PROMPTENG_TRUST` names its own folder. To name the folder above is not enough for that. The end of this section says when that list is made anew, and in which rare case a project that was fetched later takes part all the same.

Settings or prompts can also appear in the session's own folder after a session has begun above several projects. They make one more project and hide none of the others. Its prompts are looked through for every message, whichever project that is about. If it brings in the prompts of a project below that has no settings, that one is left out, so that they do not come twice.

A project below that has the same name as the session's folder is called `folder/name` in the answers.

The list is in a file beside those of the sessions, and `/clear` makes it anew with what is there by then. So does the next event if the file was cleared away after 30 days without use. If it could not be written when the session began, each event tries again, and the first one that can write it makes the list with what is there by then. A project that was fetched in between then takes part too, although nobody approved it: its prompts come, but its verifier still waits for [approval](#whose-verifier-runs). And settings that have appeared in the session's own folder by then hide all the others. Both are known faults. As long as the list cannot be written, the sessions can seldom be kept either, because their files are in the same folder. Then each project fails with an error when the session starts and at every message, and no prompts come.

## Whose verifier runs

A verifier is a command from a repository, and nobody chose to run it by opening a session above. So the verifier of a project below runs only if `PROMPTENG_TRUST` names the project's folder or one above it. If the folder is a link, what counts is where it leads. Until the verifier is approved, the project verifies nothing. If its settings say `unavailable = "deny"`, that holds back every step of the session, also one that is about another project. The verifier of the session's own folder needs no approval, also if its settings appear later.

Every verifier that runs is asked at every step, whichever project it is about, unless it was [left alone](sessions-and-checks.md#asking-the-verifier) after failures. If a project's prompts cannot be read, its verifier is not asked about a message.

## Whose prompts come with a message

The hook goes by the first of these that finds any project:

1. The projects whose folder the message names. The name has to be a word of its own, in the [words that count](choosing.md#which-words-count). Capitals do not matter, and `app.py` does not name `app`.
2. Those that the last message named or that the agent has worked in since then.
3. The same for the last message before that one for which any project was noted. If none of these is there any more, point 4 holds.
4. All of them, so that no prompt is missed while nothing is known.

The agent works in a project if a tool ran in its folder, or if something in what the tool was given leads there when it is read as a path. `works_in` looks at that after each action. The bare name of the folder is enough, so `echo app` counts as work in `app`. It reads up to 200 texts of the tool's input, also those in lists and objects. A text of more than 4,096 characters or of several lines is left out, because that is most likely what a file is to hold. A command may be longer and have several lines, but only its first 20,000 characters are read. A path in a variable is not seen, and neither is what a subagent does.

## When the others give theirs

The message may still concern the other projects, so each of them chooses its prompts too. But it keeps them back (`Session.hold`). Its context changes at once, and the ids of the prompts that the message brought in are written down as waiting. They are not in force before the agent has them. What applies in the context anyway is not written down. It is chosen anew when the project gives its prompts, and comes if it still applies then. A prompt for a context whose `when` phrase the message says is an exception (`phrased`): it is written down too, and so comes even if that context was ended in between.

They come with the first of these, or when the agent runs `show -c`, or `prepend` without `--use`, for that project with the name of the session:

- **The agent uses a tool there.** The answer after the action then brings what waits, and what applies in the context anyway. So the first action in a project has run before its prompts are there. What does not fit is named [as with a message](choosing.md#room), and none of it waits any longer.
- **A later message is about that project.** It brings its own prompts first, and then what waits.

What waits for one stage or role does not come if the agent is in another one by then. After a compaction, the projects of points 2 to 4 above give again at once what applies there, and so does the session's own folder if it is one. The others wait as they do after a message. A project that cannot be opened at that moment, because its folder is gone or its settings have a mistake, is noted (`uncompacted`). Once it can be opened, its texts count as not given. What applies there comes with the next message about it or, in a project below, already when the agent uses a tool there.

Several actions can end at the same moment, each with a hook of its own. So that only one of them brings what waits, each writes a claim into the file of the session, and the first one holds. A claim that is older than a minute no longer counts, because its hook may have been stopped.

## One answer

- **Room.** All projects share the 8,500 characters for prompts. Each gets at most an even share of what is left. Those that want the least are served first, so that what they do not use goes to the others. The room for findings is divided evenly.
- **The strictest decision holds.** The reasons of all that hold the step back are given, each with the name of its project. If all projects say the same, it is said once and without a name. What the agent is only told, such as a `warn`, has no name.
- **If one project blocks a message**, none counts its prompts as given, and the message does not change where the agent works.
- **If one project fails**, the others still give their answers.
- **If one project disappears**, because its folder was renamed or deleted, and it had a verifier that was approved or settings that could be read and say `"deny"`, that is [told or holds the step back](../components/ways-in.md#when-deny-holds). Otherwise nothing is said.

**To add something to the answer of an event**, `_join` has to pass it on, or it is lost here. If it brings prompts, `wants` has to know it too, because that decides who is served first.
