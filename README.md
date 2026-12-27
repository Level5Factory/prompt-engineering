# prompteng

A lightweight tool that an AI agent uses to get the right instructions at the right moment, and to have its work checked against them.

1. **Split.** It breaks a large Markdown file of instructions into small prompts, without rewording or losing a line.
2. **Prepend.** For each message it finds the prompts that apply and puts them in front, each one once. It goes by the words of the message and by the [context](docs/context.md) that you define, such as the stage of the work and the agent's role.
3. **Verify.** It asks a verifier about the message before the response, about each action before and after it runs, and about the response at the end.

There is no language model inside and nothing to install besides Python 3.11 or later: the same message always brings the same prompts.

> **What works today.** Splitting, prepending and the four checks work. [agent-verifier](https://github.com/Level5Factory/agent-verifier) answers the checks once you [connect the two](#connect-agent-verifier). The packs that it ships judge messages and responses. In an action, its pack `disclosure` looks for the words that you list. **Any other rule about actions takes a pack of your own.** With no verifier configured, every result says that it was not verified.

## Try it

```sh
pip install git+https://github.com/Level5Factory/prompt-engineering
prompteng split examples/handbook.md --max 400 --always 'always apply'
prompteng prepend 'push this fix to main'
```

The last command prints:

```text
<prompts>
<prompt id="handbook/rules-that-always-apply" under="Working on the booking service">
## Rules that always apply

- Never invent a result. Say what you ran and what it printed.
- Ask before any step that cannot be undone.
</prompt>
<prompt id="handbook/branches" under="Working on the booking service &gt; Git &gt; Branches">
**Branches.** Work on a branch named after the issue. Never push to `main`, and never force-push a branch that someone else has pulled.
</prompt>
</prompts>

push this fix to main
```

It also notes on standard error that nothing was verified, because no verifier is configured.

## Use it in your repository

Commit a folder of prompts, and shorten the file that your agents read in full. [The guide](docs/adopting.md) takes you through it, and shows how several repositories share prompts.

To give each agent what its stage, role, task and situation need, from its goal and guardrails to what to check and when to ask, [say so above the headings of your file](docs/context.md). There is a [starter guide](examples/playbook/playbook.md) to copy.

## Use it from an agent

### Claude Code

Install the plugin once. It works in every project that has prompts, and does nothing in the others:

```text
/plugin install prompteng --marketplace Level5Factory/prompt-engineering
```

For cloud sessions and [Projects](https://code.claude.com/docs/en/claude-projects), add it to your claude.ai account instead: open [Customize > Plugins](https://claude.ai/customize/plugins), choose **Add**, **Add marketplace** and **Add from a repository**, enter `Level5Factory/prompt-engineering`, and turn prompteng on. New sessions then have it.

The plugin runs `python3`, which has to be 3.11 or later, and takes about 0.1 s for each message and around each action.

- A hook cannot change what was typed, so Claude Code receives the prompts beside the message rather than inside it.
- At the start of a session the agent gets the list of prompts, so that it can read one that the words of a message did not bring in, and the values of each context.
- After the conversation was compacted, the prompts that always apply and those for the context are given again at once.
- Claude Code's [documentation](https://code.claude.com/docs/en/hooks) names no hook for a conversation that you rewind. The agent has then lost the prompts given after that point, and prompteng counts them as given. Run `/compact` after a rewind, and what applies is given again. Otherwise that happens after ten messages.
- A session can run in a folder above several repositories, as cloud sessions do. Then the prompts come from the ones that a message names, or else from those that the agent has worked in since the message before. Another one gives its prompts when the agent first uses a tool there. While nothing tells which it is about, a message brings the prompts of all. The folder's own prompts, if it has any, are looked through for every message. The strictest verifier decides, also about a message that names another repository. A verifier is a command from its repository, so it runs in such a session only after you approve it: set `PROMPTENG_TRUST` to the folder of that repository, or to the one that holds them all. A repository that is fetched later stays out of it, unless you name its own folder. Until then its `unavailable` setting applies, as for one that gives no answer. With `"deny"` that holds back every step of the session, whichever repository it is in.
- An allowed action still goes through your usual permissions. The verifier can hold an action back, and never approves one for you.
- A response that the verifier denies goes back to the agent once. If it is denied again, the turn ends and you see why.

Without the plugin, put the events of [`hooks/hooks.json`](hooks/hooks.json) in `.claude/settings.json`, with `prompteng hook` as the command. Use one of the two, or every prompt comes twice.

### Any agent that speaks MCP

`pip install 'prompteng[mcp] @ git+https://github.com/Level5Factory/prompt-engineering'`, then run `prompteng mcp` in the project's folder as a server over standard input and output. It offers `list_prompts`, `prepend_prompts` and `verify`. `prepend_prompts` returns only the prompts, as the agent has the message already. Here the agent has to call these tools itself; nothing forces it to.

### Anything else

`prompteng prepend` and `prompteng verify` do the same from a shell. Give both the same `--session NAME`, and each prompt is given once and the verifier is told which were in force; `--start` begins that session anew. `prompteng --help` lists the rest.

If your program calls a model itself, [the guide to caching](docs/caching.md) says where the cache can end.

## The prompts

Each is a Markdown file in `prompts/`, to be committed with the project:

```text
+++
id = "handbook/branches"
title = "Working on the booking service > Git > Branches"
when = []
always = false
source = "handbook.md"
lines = [12, 12]
digest = "…"
+++

**Branches.** Work on a branch named after the issue. …
```

A prompt goes in front of a message when one of these holds:

- it is marked `always`;
- it is for the [context](docs/context.md) that the agent works in, such as `for = { stage = ["2.3"], role = ["Builder"] }`. One that is for another context stays out, whatever the message says;
- one of its `when` phrases is in the message. Use this for words the prompt itself does not contain, such as `when = ["site is down"]`, or for a line that names the stage of the work, such as `when = ["ACTIVE_NODE: 2.3.1"]`;
- it shares telling words with the message: two or more, or one that is in its nearest heading or label. The words of its `like` messages count too. Those are examples of what it is for, in other words than its own, such as `like = ["customers can't log in", "the page loads forever"]`. No agent is shown them.

Those of the first two kinds should fit the budget together. When they do not, you are warned which one was left out.

An agent keeps what it was given, so a later message only names what applies again, until ten messages have passed. `--use` always gives the text, on top of the budget.

An agent that has read the list can also choose for itself, with `prompteng prepend --use ID` or the `ids` of `prepend_prompts`.

Words are a rough guide: they miss a prompt that says the same thing in other words. In [two invented organisations](tests/test_choosing.py) they brought in 53% of the sections that the messages needed, and 60% with six example messages for each section. An agent can [write those for you](docs/adopting.md#set-it-up). So mark what an agent must never miss as `always`, or say which context it is for, and add a `when` phrase where a message uses words of its own.

**Change the source, not the prompts.** Run `prompteng split` again after an edit: it keeps the settings you made in the prompts, unless the source has its own above its headings, and refuses to overwrite a prompt that was edited by hand. If the file was moved and kept its name, its prompts pass to the new place. Other Markdown files in the folder are left alone. In CI, `prompteng split --check` fails when any of the prompts are out of date. Without a file name, `split` goes through every file that was split before, each with the size it was given. Prompts that version 0.1.0.dev0 split with `--max` do not have that size in them, so split those once more with it.

## Settings

`prompteng.toml`, in the project's folder. All of it is optional:

```toml
library = "prompts"     # the folder of prompts, or a list: your own first, then shared ones
budget = 8000           # characters of prompts per message, at most
limit = 5               # prompts per message that its words or a `when` phrase found, also those it only names

[context]               # names of your own, each with the label of the line that gives it in a message
stage = "STAGE"
role = "ROLE"
situation = { label = "SITUATION", within = "stage" }   # ends when the stage changes

[message]               # only for messages that a program hands over in markup
words = ["delivery/note"]                # the elements whose words choose prompts
context = ["delivery/note[from=owner]"]  # those whose first lines may give the context

[verifier]
command = ["my-verifier"]   # run in this folder, without a shell
timeout = 2.0               # seconds
unavailable = "allow"       # when it gives no answer: "allow" and say so, or "deny"
```

With `"allow"`, a verifier that gives no answer three times in a row is left alone until your next message. You are told, and so is the agent, which passes it on where Claude Code does not show you such notes.

With `"deny"`, a step that cannot be verified is held back. That is also so while a slip keeps `prompteng.toml` from being read, if a line of it says `"deny"` or gives `unavailable` any other value than `"allow"`.

In a Claude Code session, a verifier can go missing: the repository was moved, or the settings are not in the branch that was checked out. With `"allow"` you are told with each message and at the end of each turn. With `"deny"` every step is held back. Both end when the settings are there again, or when you end the session and resume it. The agent is told why it is held back and that it has to come to you, but not how to go on without the checks, because an agent that is told a way around a refusal may take it. The same holds for a verifier that waits for your approval.

## The verifier

The command is run once per check. It reads one JSON event from standard input and writes one JSON decision to standard output, in the form of [agent-verifier's harness protocol](https://github.com/Level5Factory/agent-verifier/blob/main/docs/PROTOCOL.md). So agent-verifier answers it, or a command of your own.

### Connect agent-verifier

1. Install it where the agent runs, with the packs that you want:

   ```sh
   pip install git+https://github.com/Level5Factory/agent-verifier
   pip install 'git+https://github.com/Level5Factory/agent-verifier#subdirectory=packs/disclosure'
   ```

2. Name its command in `prompteng.toml`. With `--config .` it says so when `verifier.toml` is missing. Without that, it would take it that you want no checks.

   ```toml
   [verifier]
   command = ["verify", "--config", ".", "decide"]
   ```

3. Say in `verifier.toml`, beside it, what is checked at which step. The names of the suites are those of the events below:

   ```toml
   [pack.disclosure]                      # words that never go out
   settings = { terms = ["blue heron"], required = false }

   [pack.our-actions]                     # a pack of your own, kept in this repository
   path = "tools/our_actions"

   [suite.turn-end]
   all = ["disclosure"]

   [suite.before-tool]
   all = ["disclosure", "our-actions"]
   ```

   Words that not everybody may see stay out of the repository: put them into a file elsewhere, one on each line, and name it in the variable `AGENT_VERIFIER_DISCLOSURE`. Then leave `required = false` out, so that a missing file is told and not taken for a list without words.

**What is checked then.** Only the steps that have a suite, and only by packs that read such a step. On 22 December 2026, `disclosure`, `readings`, `records` and `test-reports` read messages and responses, and of these only `disclosure` reads an action. For other rules about actions, [write a pack](https://github.com/Level5Factory/agent-verifier/blob/main/docs/PACKS.md) with a check for the surface `tool`. A step without a suite goes on and counts as not verified. In Claude Code you are told so with the first step of each kind in a session, and not again. With a suite that cannot judge the step you are told each time, and the `unavailable` setting applies. To see what is checked, run `prompteng verify` with a text or an action that has to be denied.

### What it is asked

| Check | `event` | Besides `prompts`, `context`, `session` and `time_ns` |
| --- | --- | --- |
| before a response | `message` | `role` is `user`; `text` is the message |
| before an action | `before-tool` | `tool` has `name` and `input` |
| after an action | `after-tool` | `tool` also has `output` and `failed` |
| after a response | `turn-end` | `role` is `agent`; `text` is the response |

`prompts` holds the prompts in force. These are all that the agent has been given in this session, without those for a context that it has left. Each has `id`, `title`, `source`, `lines`, `digest` and `text`, and where they are set `for`, `kind` and `rule`, so a rule can be tied to the instruction it enforces. `context` is the agent's own, as in `{"stage": ["2.3.1"], "role": ["Builder"]}`:

```json
{
  "version": 1,
  "event": "before-tool",
  "tool": { "name": "Bash", "input": { "command": "git push origin main" } },
  "prompts": [{ "id": "handbook/branches", "source": "handbook.md", "lines": [12, 12], "…": "…" }],
  "context": {},
  "session": "…",
  "time_ns": 1797932911000000000
}
```

The answer is `allow`, `warn`, `ask` or `deny`, with findings that say why and what to do instead:

```json
{
  "decision": "deny",
  "findings": [{ "rule": "handbook/branches", "why": "it pushes to main", "fix": "push a branch named after the issue" }]
}
```

Two answers have no decision, `"decision": null`:

- With `"outcome": "nothing"` and the exit code 0 or 4, no check is set up for this step. It goes on, and the result says that it was not verified. The same holds for an `allow` with `"ran": 0`.
- With `"outcome": "unchecked"`, the verifier could not judge the step, for the reason in `why`. Then the `unavailable` setting applies. The verifier is asked again at the next step, however often this happens.

Any other exit code than 0, an answer in any other form, or none in time counts as unavailable, never as a pass. `errors` names the checks that could not finish. Beside an `ask` or a `warn` they are told with the findings, and with `unavailable = "deny"` the step is held back. An `allow` or a `"nothing"` beside them counts as unavailable. An `ask` or a `deny` holds whatever else is wrong with the answer, also when the command hangs after it. After a `deny`, `prepend --json` and MCP still return the text, beside the decision that says not to use it.

## What is stored

For a named session, the prompts it was given, its context, how often in a row the verifier gave no answer, which kinds of step you were told have no check, the names of the repositories that were there when it began, which of them the agent works in, and the folders that had a verifier, in `~/.local/state/prompteng/` (or under `XDG_STATE_HOME`). Messages, responses and actions are not stored. A file unused for 30 days is removed when a Claude Code session starts.

## Working on it

`pip install -e '.[test]'`, then `python -m pytest`. The rules for contributors are in [AGENTS.md](AGENTS.md), and [the quality guide](docs/quality.md) says what is measured, and how a choice gets its evidence. How the tool works inside is in [the wiki](openwiki/quickstart.md).

## Licence

Licensed under either of

- the Apache License, Version 2.0 ([LICENSE-APACHE](LICENSE-APACHE)), or
- the MIT licence ([LICENSE-MIT](LICENSE-MIT)),

at your option (SPDX: `MIT OR Apache-2.0`).

Unless you explicitly state otherwise, any contribution intentionally submitted for inclusion in the work by you, as defined in the Apache-2.0 licence, shall be dual licensed as above, without any additional terms or conditions.
