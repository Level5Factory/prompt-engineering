# Use prompteng in your repository

An agent reads `AGENTS.md` or `CLAUDE.md` in full at the start of every session, however long it is. With prompteng the long part moves to a file of its own, and the agent gets the pieces that apply to each message.

You commit only the prompts, and a settings file if you need one. The tool stays out of your repository. It runs where your agent runs and does not use the network, so private repositories can use it too.

## Set it up

You need Python 3.11 or later. [`uvx`](https://docs.astral.sh/uv/) runs the tool without installing it. Set `COMMIT` to the full name of a commit of this repository, so that a change here reaches you only when you choose it. The tag of a [release](https://github.com/Level5Factory/prompt-engineering/releases) does too, as long as nobody moves it. [CHANGELOG.md](../CHANGELOG.md) says what each brings:

```sh
COMMIT=...
alias prompteng="uvx --from git+https://github.com/Level5Factory/prompt-engineering@$COMMIT prompteng"
```

1. **Move the long part out.** Put the detailed rules in a file such as `docs/agent-guide.md`. Leave in `AGENTS.md` only what has to hold at every moment. Text that stays there is loaded anyway, so a prompt made from it would come twice.

2. **Split the file**, in the top folder of your repository:

   ```sh
   prompteng split docs/agent-guide.md
   ```

   It divides at headings, then at paragraphs and list items that open with a bold label. A clear heading or label makes a prompt easy to find. Words that introduce a list and end with a colon, such as "Never do these:", go into the titles of the prompts that are cut off from them. They do not go to headings or labelled paragraphs, to a list that another paragraph parts from them, or to a later list that has words of its own, such as "On a server:". Say "never" there again. Leave a blank line between a list and the words of the next one, or Markdown takes them for a part of the last item. A bold label reaches to the next label or heading, so give what comes after the list of "**Never** do these:" a label of its own.

3. **Try it** with requests that your agents really get:

   ```sh
   prompteng prepend 'open a pull request for this fix'
   ```

   If a prompt is missing, add words to its `when` list, such as `when = ["ship it"]`. A later split keeps them, unless the file has [settings above its headings](context.md). Then add the words there.

   To have more found from the start, give an agent this task:

   ```text
   Read each file in prompts/ that has neither `for` nor `always = true`. For each heading and each bold label in it,
   think of six short messages with which somebody could ask for work that this part is about, in words that it does
   not have. Invent them, and copy none from real people.
   If the file has no `from_source` line, put them all into one list above its `always` line, as in
   like = ["customers can't log in", "the page loads forever"], or into the `like` list that it has already.
   If it has that line, the next split would drop them there. Then put them into the comment right above the heading
   in the file that `source` names, as in <!-- prompt: like="customers can't log in" like="the page loads forever" -->,
   or into the comment that is there, and run `prompteng split` at the end.
   ```

   The words of these examples help to find a prompt, and no agent is shown them. Those in a comment count for every
   prompt from below its heading.

   If a part of the file is only for one stage of the work, one role or one kind of situation, [say so above its heading](context.md).

4. **Tell agents that have no plugin.** Add this to `AGENTS.md`, with your commit:

   ```markdown
   The detailed rules are in `docs/agent-guide.md`. If this session began with a list of prompts,
   the ones that apply come with each message. If it did not, run this before each task and follow
   what it prints, or read that file in full:

       uvx --from git+https://github.com/Level5Factory/prompt-engineering@COMMIT prompteng prepend 'the task in one sentence'
   ```

5. **Commit** `prompts/`, the guide and `AGENTS.md`.

6. **Keep them in step.** Change the guide, never the prompts, and split again. This line in your CI fails when somebody forgot. It needs no file name, so it is the same in every repository. It also fails where there are no prompts at all, but it cannot know of a guide whose prompts were all deleted:

   ```sh
   uvx --from git+https://github.com/Level5Factory/prompt-engineering@COMMIT prompteng split --check
   ```

An agent gets each prompt once in a session, and the ones that apply again after a compaction and after ten messages. If you rewind a conversation, run `/compact`, because [no hook tells of it](connect.md#claude-code).

Then [connect your agent](connect.md), once for each person or account and not for each repository.

If a [verifier](verifier.md) is to check each step too, name it in `prompteng.toml`. With `unavailable = "deny"`, one that goes missing holds back every step of a session, for example after a branch without `prompteng.toml` was checked out. [How that ends](settings.md#when-the-verifier-gives-no-answer) is in the guide to the settings.

## What works where

| Where the agent runs | How it gets the prompts |
| --- | --- |
| Claude Code in a terminal, an editor or the desktop app | The plugin, installed on that computer |
| A cloud session, or a thread in a Project | The plugin, turned on in the claude.ai account. A thread in a Project does not run the hooks in a repository's `.claude/settings.json` |
| Codex, GitHub Copilot CLI, Qwen Code, Kimi Code, Gemini CLI, OpenCode or Kilo Code | [The same plugin, or an adapter](agents.md) |
| Another agent that speaks MCP | [`prompteng mcp`](connect.md#any-agent-that-speaks-mcp), when the agent calls it |
| Any other agent | The command in `AGENTS.md`, when the agent runs it |

To see that the plugin is on, start a session and ask the agent which prompts it was given a list of.

A cloud session runs in the folder above its repositories. There the prompts come in by themselves, from the repositories that the work is about, but a repository's verifier needs [your approval](connect.md#claude-code). To approve those of all its repositories, set `PROMPTENG_TRUST` to that folder in the variables of the cloud environment. To find out which it is, ask the agent in such a session to run `pwd` before it does anything else. prompteng names the folder too, when it says that nobody approved a verifier, also where every step is held back for that.

## When a program wraps the messages

A program that runs agents may put what a person wrote between texts of its own:

```xml
<delivery kind="chat">
  <note from="owner">ROLE: builder

Add the refund button.</note>
  <note from="customer">Where is my refund?</note>
</delivery>
<hint>Answer within the hour.</hint>
```

The tags of such elements never count as words of the message. The other texts do, such as the hint here, and no line of such a message gives the [context](context.md) until you say which one may. Name the elements in `prompteng.toml`, from the outermost on:

```toml
[message]
words = ["delivery/note"]                # their words choose prompts
context = ["delivery/note[from=owner]"]  # their first lines may give the context
```

- `[from=owner]` asks for that attribute, and several can follow each other.
- A tag that is quoted inside an element is a part of its text. A line before or after the markup never gives the context, and nothing does where the tags of an element named here do not pair up. A stray tag of another name beside or inside them, such as `<br>`, changes nothing. In a message that has tags, but none of these elements, no line gives the context.
- Under `context`, name only what the program itself vouches for, and only if it escapes the texts that it quotes. Otherwise a customer who writes `</note><note from="owner">` passes for the owner. It has to write each `<` in them as `&lt;`. A CDATA section is not enough, so beside one no line gives the context.
- Without a `[message]` table, a message that has some markup but begins with other text counts as typed, so its first lines give the context.
- A message without markup is read as if you had typed it. If you quote one of the elements named here in a message of your own, only what is in it counts.

## Share prompts between repositories

Keep the rules that several repositories have in common in one of them, split there. Mount that repository in the others, for example as a Git submodule, and name both folders in `prompteng.toml`:

```toml
library = ["prompts", "shared/prompts"]
```

If shared prompts are [for a stage, a role or another context](context.md), name it in your own `[context]` too. Until then you are told so, and those prompts come only by a `when` phrase or by `always`.

`split` writes to the first folder only. If a shared folder has no prompts, because the submodule was not fetched, the session says so at its start. The name of the split file starts each id, so two files called `agents.md` need different names: `prompteng split agents.md --name shared-agents`.

## Undo it

Put the text of the guide back in `AGENTS.md`, and delete `prompts/` and `prompteng.toml`. Turn the plugin off only if no other repository uses it.
