---
id: concepts-choosing
type: concept
title: How prompts are chosen
description: What brings a prompt in or keeps it out, how words and contexts are compared, and what goes when there is no room.
tags: [context, search, budget]
links:
  - rel: depends-on
    to: processes-splitting
verified:
  - by: openwiki/0.11.0
    at: 2026-12-22T14:55:22.155Z
sources:
  - id: openwiki-source-0f561ca7c1792953aa94924f
    resource: repo://src/prompteng/choose.py
  - id: openwiki-source-6a337467c611e1c588a6d4bb
    resource: repo://src/prompteng/context.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T14:55:22.155Z" }
---

# How prompts are chosen

`choose` in `choose.py` decides which of the [prompts that split has written](../processes/splitting.md) go with a message. It uses no language model and nothing random: with the same prompts, settings, message, context and memory of what the agent has, the result is the same.

## The order

1. **What applies whatever the message says:** the prompts for this context, and those marked `always`. The more names a prompt sets, such as a stage and a role, the later it comes. So the most special ones are last.
2. **What has a `when` phrase** that is in the message.
3. **What shares words** with the message, the best match first.

An agent can name prompts by id instead. These replace 2 and 3, and come before 1.

To see why a prompt came, run `prompteng prepend --json` with the message, and with the context in `-c`. It gives the reason for each prompt that came, and lists what was left out, given before or ended. A prompt that is in none of these lists was brought in by nothing, its context kept it out, or the agent has it already and `limit` was reached. Leave out the `--session` of a running agent, because the command counts as a message there and changes what the session remembers.

An edit of the source has no effect until the next split. `prompteng split FILE --check` tells you if one is due, if you give it the same `--max` and `--name` as the split.

## Contexts

A project names its own contexts, such as `stage` or `role`, in `prompteng.toml`. The code knows none of them. `fits` in `context.py` compares what a prompt is for with where the agent is, and has three answers:

| Answer | When | What it means for the prompt |
| --- | --- | --- |
| yes | Each name that the prompt sets has a value that fits | It applies whatever the message says |
| no | One of the names has only other values, or was ended | It stays out |
| not known | Nothing speaks against it, but one of the names was never given | It comes only by `always` or by a `when` phrase |

A prompt that is for no context gets a yes too. `choose` then wants `always`, a phrase or shared words before it comes.

A value covers what is below it: `2.3` fits `2.3.1`, but not `2.30`. Capitals do not matter.

There are two exceptions to "it stays out". A `when` phrase also brings in a prompt whose context was ended, if its other names do not speak against it, because the message may be about a new situation. And a prompt that the agent names by id comes in any context.

**Where values come from.** [docs/context.md](../../docs/context.md#3-give-the-context) says how to give a context. `from_message` reads the lines at the top of a message, and `from_pairs` what `-c` or MCP gives. If both give the same name, the value from `-c` or MCP is used. `from_message` stops at the first line of another form, so that a text pasted further down cannot change the agent's role. That is no help if the pasted text is at the very top. What the lines give for one name is cut at 100 characters, because a whole task written there would come back in front of every message. `from_pairs` refuses more than that.

**What ends with what.** `follow` applies the changes to the context. When a value becomes another one or is ended, what the settings put `within` it ends too, unless the same change gives it again. The same then goes for what lies within that. The first value that a name gets ends nothing, and neither does the same value given again.

**A slip.** If a value fits no prompt although there are prompts for other values of that name, the agent and the person are told, with the values that there are. This is said when the context changes, and not with every message.

## Words

Prompts that are for a context are never found by words, because out of place they can mislead. The others are ranked with BM25, a common formula for text search:

- Words are compared in lower case, without very common ones and single characters, and with their endings cut in a rough way. The message and the prompts are treated alike.
- The lines at the top of a message that give the context are words of the message too.
- From the title, only the nearest heading or bold label counts, and not the words that introduce a list. A word there counts as three in the text.
- A prompt needs one word of that heading, or two or more shared words that are rare enough together. It also has to reach half the score of the best one.
- If only one prompt has a word, that word weighs 1, however large the library is.

A `when` phrase is compared as whole words that stand next to each other in the same order. Their endings are cut too, but very common words count here.

A prompt that says the same in other words is missed. That is what `when` is for.

## Room

`budget` counts the characters of the whole block, tags included. `limit` counts only what the message brought in, by phrase or by words. A prompt that does not fit does not stop a shorter one after it.

If something does not fit that applies whatever the message says, the person gets a warning, and the agent is told to read it before it goes on. The general prompts get room first, so it is mostly the most special one that is left out. Of the rest, up to ten are named, so that the agent can read them. These names take room too. When the block is too long, the prompts that the message brought in go first, then the names one by one, and only then what applies whatever the message says.

Prompts that the agent asks for by id come on top of the budget. Otherwise an agent on MCP could never read one that is longer than the budget.

A text that the agent [still has](sessions-and-checks.md) is not repeated. The block names the prompt if the message brought it in, or if its context has come back. For what has applied all along, one sentence says that it still does.

## The block

`render` writes the prompts between `<prompts>` tags, each with its id, its kind and the headings above it. Here the agent is also told what did not fit, what no longer applies and which value was not recognised. `prepend` puts the block in front of the message and leaves the message exactly as it was. If there is nothing to say, there is no block.
