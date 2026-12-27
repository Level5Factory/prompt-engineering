# prompteng

An AI agent reads its instruction file, such as `AGENTS.md` or `CLAUDE.md`, in full at the start of every session, and those files tend to grow. prompteng cuts a long one into small prompts and gives the agent only those that fit each message. It is for anybody who works with an AI agent, such as Claude Code, Codex, Copilot or Gemini CLI, and has more rules than fit on a page or two. It is not tied to one company's agent or model.

It can also ask a program of your choice to check each message, action and response.

**State:** early, and usable. It needs Python 3.11 or later, and nothing else: no account, no key and no network while it runs. Its tests run on Linux. It is free. This repository is called prompt-engineering, and the tool and its command prompteng.

## When it helps

- Your instruction file is long, and most of it is about something else than the task at hand.
- Your agents have different jobs, or work in stages, and each needs other rules.
- You want a program to look at what an agent does, and to be told when nothing was checked.

Something else fits better when

- your file is short. Leave it whole: then cutting it up saves next to nothing.
- something must never happen. A prompt only asks, so take the permission away instead. A [check of each step](docs/verifier.md) can add to that, and doesn't replace it.

What it saves is text that an agent reads. Whether the agent's work gets better too [is not known yet](docs/quality.md#what-we-still-only-assume).

## Try it

This uses an invented example and changes nothing outside the new folder:

```sh
git clone https://github.com/Level5Factory/prompt-engineering
cd prompt-engineering
python3 -m venv .venv
. .venv/bin/activate
pip install .
prompteng split examples/handbook.md --max 400 --always 'always apply'
prompteng prepend 'push this fix to main'
```

`split` cuts the [handbook](examples/handbook.md) into prompts of at most about 400 characters, and marks one of them to come always. `prepend` puts those that fit in front of the message. It says that nothing was verified, because no program that checks is set up, and prints:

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

Everything else in the handbook, such as the rules for refunds and for the database, stays out.

## How it works

1. **Split.** It breaks a Markdown file into small prompts at its headings and labels, without rewording or losing a line. You keep editing the file, and split it again.
2. **Prepend.** It finds prompts by the words of the message, and by a [context](docs/context.md) if you define one, such as the stage of the work or the agent's role. An agent gets each prompt once, and not again with every message.
3. **Verify.** If you name a [verifier](docs/verifier.md), it is asked before each response, before and after each action, and after the response. In [an agent that runs hooks](docs/agents.md) that happens by itself. Elsewhere your agent or a script has to ask.

There is no language model inside: the same message always brings the same prompts. Words miss a prompt that says the same thing in other words, so [mark what an agent must never miss](docs/prompts.md#when-a-prompt-is-chosen).

## Use it in your project

1. [Put your own prompts into your repository](docs/adopting.md).
2. [Connect your agent](docs/connect.md). For Claude Code that is a plugin. It works in every project that has prompts, and does nothing in the others:

   ```text
   /plugin install prompteng --marketplace Level5Factory/prompt-engineering
   ```

   Codex, GitHub Copilot CLI, Qwen Code and Kimi Code take the same plugin, and there are [adapters](docs/agents.md) for Gemini CLI, OpenCode and Kilo Code. Any other agent can use MCP or the command line.

| Read | To |
| --- | --- |
| [Use prompteng in your repository](docs/adopting.md) | set it up, share prompts between repositories, or remove it again |
| [Connect your agent](docs/connect.md) | use it from Claude Code, over the Model Context Protocol (MCP) or from a shell |
| [Which agent can do what](docs/agents.md) | use it in Codex, Copilot CLI, Qwen Code, Kimi Code, Gemini CLI, OpenCode or Kilo Code, and see what works there |
| [Write an adapter](docs/adapters.md) | connect an agent that is not in that list |
| [The prompts](docs/prompts.md) | see what is in a prompt's file, and when it is chosen |
| [Stages, roles and other contexts](docs/context.md) | give each agent only what its place in the work needs, with a [starter guide](examples/playbook/playbook.md) to copy |
| [Settings](docs/settings.md) | change how much text comes, and see what is stored on your computer |
| [Have each step checked](docs/verifier.md) | connect [agent-verifier](https://github.com/Level5Factory/agent-verifier), or a command of your own |
| [Prompt caching](docs/caching.md) | keep costs down in a program that calls a model itself |
| [How we measure quality](docs/quality.md) | see what is measured, and what is only assumed |

## Questions, problems and ideas

[Open an issue](https://github.com/Level5Factory/prompt-engineering/issues/new/choose). Report a security problem [in private](https://github.com/Level5Factory/prompt-engineering/security/policy).

To change something, open a pull request. The rules for that are in [AGENTS.md](AGENTS.md), for people too, and [the wiki](openwiki/quickstart.md) says how the code works inside. For the tests, run `pip install -e '.[test]'` and then `python -m pytest`.

## Licence

Licensed under either of

- the Apache License, Version 2.0 ([LICENSE-APACHE](LICENSE-APACHE)), or
- the MIT licence ([LICENSE-MIT](LICENSE-MIT)),

at your option (SPDX: `MIT OR Apache-2.0`).

Unless you explicitly state otherwise, any contribution intentionally submitted for inclusion in the work by you, as defined in the Apache-2.0 licence, shall be dual licensed as above, without any additional terms or conditions.
