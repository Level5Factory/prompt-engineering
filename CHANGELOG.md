# Changelog

What each version changes for somebody who uses prompteng. The text of a [release](https://github.com/Level5Factory/prompt-engineering/releases) comes from here. A version can be named, as in `@v0.1.0a2`, once it is on that page.

## Unreleased

**New**

- It works in other agents too, whichever company's model they use. Codex, GitHub Copilot CLI, Qwen Code and Kimi Code take the plugin, and there are adapters for Gemini CLI, OpenCode, Kilo Code and agents that take open plugins. [Which agent can do what](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/agents.md) has a table.
- Anybody can [connect another agent](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/adapters.md): `prompteng hook --agent plain` takes and gives a plain form of its own.

**When you change to it**

- A verifier gets a variable that looks like a secret, such as `SOME_API_KEY`, only if you name it [with `keep`](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/verifier.md). So name those that yours needs, and look for checks that skip themselves without their variable.
- You have nothing else to change in Claude Code, and nothing has to be split again. If you add a verifier during a session and it still has to be approved, you are told so with your next message.
- In every agent but Claude Code, a project's verifier waits until you [approve it](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/agents.md#which-verifiers-run).
- If you put `prompteng hook` into the settings of another agent yourself, name the agent with `--agent` if it is [in this table](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/agents.md#connect-it). In Codex an action that needed you ran without asking.

## 0.1.0a2

Name it as `v0.1.0a2` wherever you name a version. It is still an alpha: settings and the form of the text can change.

**New**

- A prompt can carry example messages that it is for, such as `like = ["customers can't log in"]`. Their words help to find it, and no agent is shown them. [The prompts](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/prompts.md#when-a-prompt-is-chosen) says more, and an agent can [write them for you](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/adopting.md#set-it-up).
- A README for people who don't know prompteng yet, and guides on the [prompts](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/prompts.md), the [settings](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/settings.md), the [verifier](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/verifier.md) and [connecting an agent](https://github.com/Level5Factory/prompt-engineering/blob/main/docs/connect.md).

**Changed**

- When a verifier is gone or nobody approved it, only you are told how to go on without the checks. The agent is told why it is held back, and that it has to stop and tell you.

**Mended**

- `--start` with an unknown prompt id no longer empties the session. The same goes for `start` over MCP.
- In a rare case a prompt was said to apply "still", although the agent had last been told that it had ended.

**When you change to it**

- Nothing has to be split again.
- An older version refuses a prompt that has `like`. So change the version everywhere before you write the first one: in the plugin, in continuous integration and in the commands that your agents run.
- `like` can no longer be the name of a context.

## 0.1.0a1

The first version. [Its release](https://github.com/Level5Factory/prompt-engineering/releases/tag/v0.1.0a1) says what it does.
