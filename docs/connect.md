# Connect your agent

First [put the prompts into your repository](adopting.md). Then choose the way that fits where your agent runs:

| Your agent | The way | Who starts it |
| --- | --- | --- |
| Claude Code | [The plugin](#claude-code) | It runs by itself, with each message and around each action |
| Codex, GitHub Copilot CLI, Qwen Code, Kimi Code, Gemini CLI, OpenCode, Kilo Code, or one that takes open plugins | [The same plugin, or an adapter](agents.md) | The same, as far as [each of them can](agents.md#what-works-where) |
| Another agent that speaks the Model Context Protocol (MCP) | [A server](#any-agent-that-speaks-mcp) | The agent, when it calls the server's tools |
| Anything else | [The command line](#anything-else), or [an adapter of your own](adapters.md) | Your script, or the agent |

It makes no difference which company's model your agent uses. prompteng calls none itself.

## Claude Code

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

Without the plugin, [install the command](#anything-else), and put the events of [`hooks/hooks.json`](../hooks/hooks.json) in `.claude/settings.json`, with `prompteng hook` as the command. Give it no name there, because other agents can read that file too. Use one of the two, or every prompt comes twice.

## Any agent that speaks MCP

`pip install 'prompteng[mcp] @ git+https://github.com/Level5Factory/prompt-engineering'`, then let your agent start `prompteng mcp` as a server over standard input and output. In most agents that is a few lines of settings:

```json
{
  "mcpServers": {
    "prompteng": { "command": "prompteng", "args": ["--config", "/path/to/your/project", "mcp"] }
  }
}
```

Without `--config` it uses the project whose folder the server is started in. It offers `list_prompts`, `prepend_prompts` and `verify`. `prepend_prompts` returns only the prompts, as the agent has the message already. Here the agent has to call these tools itself; nothing forces it to.

## Anything else

Install the command where your agent or script finds it, with `pip install git+https://github.com/Level5Factory/prompt-engineering`. `prompteng prepend` prints a message with the prompts that apply in front of it, and asks the verifier about it if the project has one. `prompteng verify` asks it about an action or a response. Give both the same `--session NAME`, and each prompt is given once and the verifier is told which were in force; `--start` begins that session anew. `prompteng --help` lists the rest.

If your program calls a model itself, [the guide to caching](caching.md) says where the cache can end.
