# Which agent can do what

prompteng is not tied to one company's agent or model. An agent that runs hooks gets the prompts by itself, and every step can be checked. Any other agent can use [MCP or the command line](connect.md#any-agent-that-speaks-mcp), and [anybody can write an adapter](adapters.md).

## Connect it

| Agent | How | Name for `--agent` |
| --- | --- | --- |
| Claude Code | [The plugin](connect.md#claude-code) | `claude-code` |
| [Codex](#codex) | The same plugin | `codex` |
| [GitHub Copilot CLI](#github-copilot-cli) | The same plugin | `copilot` |
| [Qwen Code](#qwen-code) | The same plugin | `qwen-code` |
| [Kimi Code](#kimi-code) | The same plugin | `kimi-code` |
| [Gemini CLI](#gemini-cli) | A few lines in its settings | `gemini-cli` |
| [OpenCode and Kilo Code](#opencode-and-kilo-code) | One file | `opencode` |
| [An agent that takes open plugins](#open-plugins) | A folder | `agent-plugins` |
| Your own, or any other | [An adapter](adapters.md) | `plain` |

The plugin finds out by itself which agent runs it, so you need the name only where you write `prompteng hook` into some settings yourself. Give it there to the agents in this table, apart from Claude Code, whose settings other agents can read too, and [to no other](adapters.md#if-the-agent-has-hooks-of-its-own-form). Without a name prompteng answers an agent that it doesn't recognise in the form of Claude Code, and one that expects another form may then go on with a step that was denied.

Like the plugin for Claude Code, each of these does nothing in a project without prompts. In all but Claude Code, a project's verifier waits until [you approve it](#which-verifiers-run). Where the way needs the command `prompteng`, install it with `uv tool install git+https://github.com/Level5Factory/prompt-engineering` or [with pip](connect.md#anything-else).

## What works where

| | Claude Code | Codex | Copilot CLI | Qwen Code | Kimi Code | Gemini CLI | OpenCode, Kilo Code | Open plugins |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tried with version | 2.1.358 | 0.180.0 | 1.0.129 | 0.32.0 | 2.11.1 | 0.74.1 | 1.19.6, 7.11.3 | 1.1, in Copilot CLI and Qwen Code |
| The list of prompts at the start | yes | yes | yes | yes | yes | yes [^1] | with the first message | yes |
| The prompts for each message | yes | yes | yes | yes | yes | yes | yes | yes |
| A denied message is held back | yes | yes | yes | yes | yes | yes | yes | yes |
| A denied action is held back | yes | yes | yes | yes | yes | yes [^1] | yes | yes |
| An action that needs you | you are asked [^9] | held back | you are asked [^9] | you are asked [^9] | held back | held back | held back | held back |
| What is found after an action reaches the agent | yes | yes | yes | yes | yes [^2] | yes [^1] | yes [^3] | yes |
| A denied response goes back once | yes | yes | yes [^4] | yes | yes [^5] | yes | yes | not checked [^6] |
| What always applies returns after a compaction | at once | at once | with the next step | at once | with the next step | after `/compress` [^7] | with the next step | after ten messages |
| Notes for you, such as "not verified" | shown | both | from the agent | both [^8] | from the agent | both | both | from the agent |

[^1]: In its terminal. An editor that starts Gemini CLI gets the prompts for each message and the check of the response, but no list and no check around an action.
[^2]: At once if Bash, Edit, Glob, Grep, Read or Write worked and gave less than 2,000 characters. Otherwise with the next step: to add something, a hook has to replace the whole output, and of a longer one, or of a picture, it doesn't see all.
[^3]: Not after a tool that failed: a plugin is not told of that.
[^4]: Copilot CLI doesn't tell its hooks what the response was. It is read from the session's record on your disk. If it isn't there in time, the response counts as not verified.
[^5]: Not with `kimi -p`, which runs no hook at the end.
[^6]: The standard gives a hook no text of the response, so there is nothing to check. If the project has a verifier, the agent is asked to tell you so when a session starts. That is also so with `unavailable = "deny"`, which holds back every other step that can't be verified.
[^7]: When Gemini CLI compacts by itself, no hook can tell. Then it returns after ten messages at the latest.
[^8]: Its terminal shows them at the end of a turn only.
[^9]: Where nobody can answer, as in a run with `-p`, the action is held back.

Where an action that needs you is held back, it stays so even if you agree to it in the chat. Run it yourself, or change that rule of your verifier.

"With the next step" means with the output of the next tool or with your next message, whichever comes first. What a subagent can't be told at once goes to the agent that started it. "From the agent" means that the agent is asked to tell you, once in each turn, since its program shows you nothing that a hook says. "Both" means that its terminal shows them, and that the agent is asked too, because it can also run where nothing shows them, such as in an editor. So in an agent whose program shows you nothing, what is wrong with the last response of a session reaches you only if you write again. The agent is not told how to go on without a verifier that is missing. [The guide to the settings](settings.md#when-the-verifier-gives-no-answer) says why, and what you can do.

One note is left out in Copilot CLI, Qwen Code, Kimi Code and open plugins, since it would come in every session: that a project has no verifier. The others show it when a session starts.

We ran each of these programs with prompts and a verifier, on Linux and with a stand-in for the model. That shows what each program passes on, and not how well a model follows it. They change often, so a later version can behave differently. If yours does, [open an issue](https://github.com/Level5Factory/prompt-engineering/issues/new/choose).

A verifier gets the names of the tools as the agent has them. The shell is `Bash` in Claude Code, Codex, Copilot CLI and Kimi Code, `run_shell_command` in Qwen Code and Gemini CLI, and `bash` in OpenCode and Kilo Code. So a rule about the shell needs each name that your agents use.

## Which verifiers run

A repository's `prompteng.toml` can name [a verifier](verifier.md), which is a command that runs with your rights. So nobody else's should run before you agree to it:

- Claude Code asks whether you trust a folder before it runs any hook there. So the verifier of that folder runs at once. In a run with `-p` it doesn't ask, so start one only in a folder that you trust.
- In every other agent a verifier waits for your approval. Some run your hooks in any folder, and others ask only in their terminal. Name the folders with the projects that you trust in the variable `PROMPTENG_TRUST`, separated by `:`, where you start the agent:

  ```sh
  export PROMPTENG_TRUST="$HOME/work"
  ```

  Such a folder also approves each project that is put into it later. If others' repositories can land there, name single projects instead.

Until then the steps go on without a check, or are held back if the project says [`unavailable = "deny"`](settings.md#when-the-verifier-gives-no-answer). You are told which it is. The prompts of a repository reach the agent in any case, as its `AGENTS.md` does.

An agent can also take variables from a project's `.env`, as Qwen Code and Gemini CLI do, and `PROMPTENG_TRUST` can be one of them. Start such an agent only in folders that you trust.

Over MCP and from a shell, the verifier of the folder runs as soon as it is asked.

## Codex

```sh
codex plugin marketplace add Level5Factory/prompt-engineering
codex plugin add prompteng@prompteng
```

Then start Codex and approve the plugin's hooks with `/hooks`. Until you do, it runs none of them.

Codex can't ask you about an action because of a hook. So an action for which the verifier says `ask` is held back, and the agent is told that only you can allow it.

## GitHub Copilot CLI

```sh
copilot plugin marketplace add Level5Factory/prompt-engineering
copilot plugin install prompteng@prompteng
```

## Qwen Code

```sh
qwen extensions install Level5Factory/prompt-engineering:prompteng
```

Qwen Code takes variables from a project's `.env`, so a project there can approve its own verifier. Start it only in folders that you trust.

## Kimi Code

Type this in Kimi Code, and then `/new`:

```text
/plugins install https://github.com/Level5Factory/prompt-engineering/tree/main
```

Without `/tree/main` it takes the last release.

## Gemini CLI

Install the command, and put this into `~/.gemini/settings.json`, or into `.gemini/settings.json` in a project:

```json
{
  "hooks": {
    "SessionStart": [{ "hooks": [{ "type": "command", "command": "prompteng hook --agent gemini-cli" }] }],
    "BeforeAgent": [{ "hooks": [{ "type": "command", "command": "prompteng hook --agent gemini-cli" }] }],
    "BeforeTool": [{ "hooks": [{ "type": "command", "command": "prompteng hook --agent gemini-cli" }] }],
    "AfterTool": [{ "hooks": [{ "type": "command", "command": "prompteng hook --agent gemini-cli" }] }],
    "AfterAgent": [{ "hooks": [{ "type": "command", "command": "prompteng hook --agent gemini-cli" }] }],
    "PreCompress": [{ "matcher": "manual", "hooks": [{ "type": "command", "command": "prompteng hook --agent gemini-cli" }] }]
  }
}
```

Gemini CLI takes variables from the `.env` of a folder that it trusts, so a project there can approve its own verifier. Trust only folders whose verifier may run.

## OpenCode and Kilo Code

Install the command, and put [`prompteng.js`](../adapters/opencode/prompteng.js) into `~/.config/opencode/plugins/` for OpenCode or `~/.config/kilo/plugin/` for Kilo Code:

```sh
curl -f --create-dirs -o ~/.config/opencode/plugins/prompteng.js \
  https://raw.githubusercontent.com/Level5Factory/prompt-engineering/main/adapters/opencode/prompteng.js
```

## Open plugins

[Agent Plugins](https://github.com/agentplugins/agent-plugins-spec) is an open format that several agents take. Install the command, and give the agent the folder [`adapters/agent-plugins`](../adapters/agent-plugins) as a plugin. Use this only for an agent that is not in the table: the ways above do more. In agents other than Copilot CLI and Qwen Code it has not been tried.
