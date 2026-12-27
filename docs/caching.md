# Prompt caching

A model can keep the beginning of a request and read it again for a fraction of the price, as long as it is the same to the last byte. What prompteng writes is made for that: it never changes a text that it gave before, and what changes least comes first.

## In Claude Code

There is nothing to set. Claude Code caches by itself, and prompteng only adds to the end of the conversation. The list at the start of a session is the same in every session in a folder, until you change the prompts.

[Other agents](agents.md) get the same text at the same places. In Gemini CLI and from open plugins the list names the session, because the commands of the agent can't find out which one they are in. So there it is the same only within a session.

## In a program of your own

**In a conversation**, keep every message as you sent it, and pass the same `--session NAME` each time. Then each prompt comes once, and the next request repeats the whole of the one before. In the Claude API one [`cache_control` for the whole request](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) is enough.

**For separate requests**, such as one for each customer, `prompteng prepend --json` also gives the text in three `parts`:

| Part | What is in it | When it changes |
| --- | --- | --- |
| `always` | the prompts that always apply | when you change them |
| `context` | the prompts for the stage, the role and so on | with the context |
| `message` | the prompts that the words of the message brought in, and the message | each time |

Joined, they are the `text`. Let the cache end after each of the first two:

```python
stays = [parts["always"], parts["context"]]
content = [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}} for text in stays if text]
content.append({"type": "text", "text": parts["message"]})
```

- **Send no `--session` here**, or the later requests leave out what the first one had.
- **What stands before them has to stay the same too**: your tools first, then the system prompt.
- **A short beginning is not cached**, and nothing says so. For Claude it takes 512 to 4,096 tokens from the start of the request on, [depending on the model](https://platform.claude.com/docs/en/build-with-claude/prompt-caching#cache-limitations). `cache_read_input_tokens` in the answer shows whether it worked.

## What still costs

**Each prompt that an agent fetches is one more request**, which reads the whole conversation again, if only from the cache. So let the prompts come with the message: give the [context](context.md) in it, and add a [`when` phrase](prompts.md#when-a-prompt-is-chosen) to a prompt that the words miss.

## How it stays that way

[`tests/efficiency.json`](../tests/efficiency.json) holds how many characters the tool adds to some invented sessions, and how many of them the next request does not repeat. A test fails when one of these numbers changes, for better or worse, by more than 2 percent and more than 10 characters, or when an agent then misses a prompt that it needs. The numbers of a real model are not in it: characters are only an estimate of its tokens.
