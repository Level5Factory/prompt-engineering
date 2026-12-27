---
id: concepts-choosing
type: concept
title: How prompts are chosen
description: Which words of a message count, what brings a prompt in or keeps it out, how contexts are compared, and what goes when there is no room.
tags: [context, search, budget]
links:
  - rel: depends-on
    to: processes-splitting
verified:
  - by: openwiki/0.11.0
    at: 2026-12-27T13:46:18.504Z
sources:
  - id: openwiki-source-0f561ca7c1792953aa94924f
    resource: repo://src/prompteng/choose.py
  - id: openwiki-source-fc592d0a73fc791f08d87038
    resource: repo://src/prompteng/cli.py
  - id: openwiki-source-6a337467c611e1c588a6d4bb
    resource: repo://src/prompteng/context.py
  - id: openwiki-source-f4e9235c8431f74a3bdca61b
    resource: repo://src/prompteng/library.py
  - id: openwiki-source-5765dd8729fdd339e22cc23c
    resource: repo://src/prompteng/message.py
  - id: openwiki-source-0473cb8370452d0a66546267
    resource: repo://src/prompteng/session.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T21:39:45.405Z" }
---

# How prompts are chosen

`choose` in `choose.py` decides which of the [prompts that split has written](../processes/splitting.md) go with a message. It uses no language model and nothing random: with the same prompts, settings, message, context and memory of what the agent has, the result is the same.

## The order

1. **What applies whatever the message says:** the prompts for this context, and those marked `always`. The more names a prompt sets, such as a stage and a role, the later it comes. So the most special ones are last.
2. **What has a `when` phrase** that is in the message.
3. **What shares words** with the message, the best match first.
4. **What an earlier message brought in** and the agent did not get yet. That is so only in a session with [several projects](several-projects.md).

An agent can name prompts by id instead. These replace 2 to 4. In the text they stand after 1, and they take no [room](#room) from the others. One that applies anyway keeps its place in 1.

To see why a prompt came, run `prompteng prepend --json` with the message, and with the context in `-c`. It gives the reason for each prompt that came, and lists what was left out, given before or ended. For a prompt that is `always` and for a context, the reason names the context, even if that is not known. A prompt that is in none of these lists was brought in by nothing, or its context kept it out. Leave out the `--session` of a running agent, because the command counts as a message there and changes what the session remembers.

An edit of the source has no effect until the next split. `prompteng split --check` tells you if one is due.

## Which words count

A program that runs agents can hand a person's words over in markup, between texts of its own. `message.py` reads such a message, and [docs/adopting.md](../../docs/adopting.md#when-a-program-wraps-the-messages) says how to set it up under `[message]`. The result, `Said`, has two parts: the words that choose prompts, and the texts whose first lines may give the context. The agent and the verifier still get the message as it came.

- **Without markup** all of the message counts for both.
- **With settings for it**, any tag in the message is enough to make it a program's. Then only the elements under `context` can give the context. The words of the elements under `words` choose the prompts. If there are no such elements, those of all the text do. If there are some, but without a word in them, neither a phrase nor shared words bring in a prompt.
- **Without settings**, a message that begins with a tag cannot give the context, because nobody has said whose words are whose. One that begins with other text counts as typed.

Where all of the text chooses the prompts, tags are not words. But they are taken out only if the message has at least one element with both its tags, so that somebody can still write `List<String>`. In an element under `words` none is taken out.

Anybody can write a tag, so the reading is strict where it is about the context. What is inside an element is its text, also a tag that somebody quotes there. If the tags of a name do not pair up, no element of that name counts at that level, and the quoted ones are counted for that too. And in markup with a CDATA section no line gives the context, because `message.py` does not know what such a section hides. It cannot see that a customer has closed an element and opened another one, though. Only the program can prevent that, by escaping what it quotes.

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

**Where values come from.** [docs/context.md](../../docs/context.md#3-give-the-context) says how to give a context. `from_message` reads the lines at the top of a message, or of the elements that may give them, and `from_pairs` what `-c` or MCP gives. If both give the same name, the value from `-c` or MCP is used. If several elements of one message give it, the last one is used, first by the order of the settings and then by that of the message. Several lines with one name in the same element or typed message count together. The first line has to begin with a label of the project. After it, `from_message` passes over lines such as `BUDGET: 5`, and stops at the first one that begins neither with a label of the project nor with one word and a colon. So a text that is pasted below an empty line cannot change the agent's role. One that is pasted at the very top, or right below the labels, can. What the lines give for one name is cut at 100 characters, because a whole task written there would come back in front of every message. `from_pairs` refuses more than that.

**What ends with what.** `follow` applies the changes to the context. When a value becomes another one or is ended, what the settings put `within` it ends too, unless the same change gives it again. The same then goes for what lies within that. The first value of a name that was neither given nor ended before ends nothing, and neither does the same value given again.

**A slip.** If a value fits no prompt although there are prompts for other values of that name, the agent and the person are told, with the values that there are. This is said when the context changes, and not with every message.

## Words

Prompts that are for a context are never found by words, because out of place they can mislead. The others are ranked with BM25, a common formula for text search:

- Words are compared in lower case, without very common ones and single characters, and with their endings cut in a rough way. The message and the prompts are treated alike.
- The lines at the top that give the context are words like the others.
- From the title, only the nearest heading or bold label counts, and not the words that introduce a list. A word there counts as three in the text.
- The words of the example messages under `like` count as words of the text. They are only searched: neither the block nor `prompteng list` shows them, and the verifier is not told of them.
- A prompt needs one word of that heading, or two or more shared words that are rare enough together. It also has to reach half the score of the best one.
- If only one prompt has a word, that word weighs 1, however large the library is.

A `when` phrase is compared as whole words that stand next to each other in the same order. Their endings are cut too, but very common words count here. A phrase without a letter or a digit is refused, because it would leave nothing to compare.

A prompt that says the same in other words is missed. That is what `when` and `like` are for. A phrase of `when` that is in the message brings its prompt in whatever the other words are, as far as there is room and no [context](#contexts) keeps it out. `like` only gives it more words by which it can be found, and changes nothing for a prompt that is for a context.

## Room

`budget` counts the characters of the block with its tags. If the agent asks for prompts by id, these come on top of it, because otherwise an agent on MCP could never read one that is longer than the budget. In that case neither these prompts nor the tags of the block, the line with the context, the names of what no longer applies and the note on a value that was not recognised are counted. `limit` counts only what this message or an earlier one brought in, by phrase or by words. One that the agent still has takes a place too, although it is only named. A prompt that does not fit does not stop a shorter one after it. The block can still get too long with the names in it, of what did not fit or of what was given earlier. Then prompts and names come out until it fits. If there was a prompt in it that the agent did not ask for by id, all that was left out is tried once more after that.

If something does not fit that applies whatever the message says, the person gets a warning with all the names, and the agent is told to read it before it goes on. It gets up to ten of the names, and how many more there are. The general prompts get room first, so it is mostly the most special one that is left out. Of the rest, up to ten are named, so that the agent can read them. It does not learn that there are more. These names take room too. When the block is too long, the prompts that the message brought in go first, then the names one by one, and only then what applies whatever the message says.

A text that the agent [still has](sessions-and-checks.md) is not repeated, unless the agent asks for it by id. The block names the prompt if the message brought it in, also beyond `limit`, or if its context has come back. For what has applied all along, one sentence says that it still does.

## The block

`divide` writes the prompts between `<prompts>` tags, each with its id, its kind and the headings above it. It returns the text in three `Parts`. What changes least comes first, so that a model can read the beginning again from its cache. [docs/caching.md](../../docs/caching.md) says how a program uses that.

1. `always` has the opening tag and the prompts that always apply and are for no context.
2. `context` has a line with the context, if there is one, and the prompts for a context that apply. This includes those that are `always` for a context that is not known.
3. `message` has the other prompts, which the message brought in or the agent named, and then the message exactly as it was. Between them the agent is told which value was not recognised, what still applies, what no longer does and what did not fit.

`render` joins them without the message, and `prepend` with it. If there is nothing to say, there is no block, and the text is the message alone.

**To tell the agent something new,** put it in the third part, unless it is the same for every message, and into the condition at the top of `divide`. Otherwise it is lost when there is nothing else to say. And leave out what differs from session to session. That is why the command to read a prompt says `--here` and not the name of the session, [where that works](../components/ways-in.md#the-command-line).
