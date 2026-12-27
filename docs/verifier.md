# Have each step checked

A verifier is a command of your choice that looks at what the agent does. prompteng asks it before each response, before and after each action, and after the response. prompteng itself judges nothing: without a verifier every result says that it was not verified.

What a `deny` does depends on where your agent runs:

- **In Claude Code**, with [the plugin](connect.md#claude-code), every step is checked without anybody asking. An exception is a session in a folder above several repositories, as in the cloud: there a repository's verifier runs only once you have [approved it](connect.md#claude-code). A message or an action that the verifier denies is held back. A response goes back to the agent once. An action that is denied only after it has run can't be undone, so the agent is told.
- **In another agent that runs hooks**, the same happens as far as [that agent lets a hook do it](agents.md#what-works-where). There you first [approve the verifier](agents.md#which-verifiers-run). An action that needs you is held back where the agent can't ask you.
- **Over MCP and from a shell** your agent or a script has to ask, and to heed the answer. Nothing forces it to.

**When the verifier gives no answer, the step goes on**, and you are told that it was not verified. After three steps in a row without an answer it is not asked again until your next message. To have every step denied that gets no answer, set [`unavailable = "deny"`](settings.md#when-the-verifier-gives-no-answer). A step for which you have set up no check goes on in any case. So a verifier catches slips, but for something that must never happen, take the permission away.

You name the command in [`prompteng.toml`](settings.md). It is run once per check. It reads one JSON event from standard input and writes one JSON decision to standard output, in the form of [agent-verifier's harness protocol](https://github.com/Level5Factory/agent-verifier/blob/main/docs/PROTOCOL.md). So agent-verifier answers it, or a command of your own.

**It gets no variable that looks like a secret**, because a model is shown what a verifier finds. That goes by the name, as with `SOME_API_KEY`, or by the value, such as an address with a password or a token in it, which `HTTPS_PROXY` can be. It is a guess, so don't rely on it for a secret with a plain name. If your verifier needs such a variable, name it in `prompteng.toml`: `keep = ["DATABASE_URL"]`.

- **The value of a variable that you name is left out of what the verifier says**, and so is the password or token in an address. What is shorter than eight characters is not, nor is any other part of the value, or the value in another form, such as Base64.
- **The settings that git takes from variables**, `GIT_CONFIG_COUNT` and those with a number, come all together. If one of them looks like a secret, none comes until you name that one.
- **When the verifier fails and names a variable that it was not given**, the note says so. But a check that skips itself without its variable passes as before, so look for such checks in yours.

## Connect agent-verifier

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

**What is checked then.** Only the steps that have a suite, and only by packs that read such a step. Of [the packs that come with agent-verifier](https://github.com/Level5Factory/agent-verifier/blob/main/docs/PACKS.md#3-the-packs-here), `disclosure`, `readings`, `records` and `test-reports` read messages and responses so far, and of these only `disclosure` reads an action. For any other rule about actions, [write a pack](https://github.com/Level5Factory/agent-verifier/blob/main/docs/PACKS.md) with a check for the surface `tool`. A step without a suite goes on and counts as not verified. In Claude Code you are told so with the first step of each kind in a session, and not again. With a suite that cannot judge the step you are told each time, and the `unavailable` setting applies. To see what is checked, run `prompteng verify` with a text or an action that has to be denied.

## What it is asked

| Check | `event` | Besides `prompts`, `context`, `session` and `time_ns` |
| --- | --- | --- |
| before a response | `message` | `role` is `user`; `text` is the message |
| before an action | `before-tool` | `tool` has `name` and `input` |
| after an action | `after-tool` | `tool` also has `output` and `failed` |
| after a response | `turn-end` | `role` is `agent`; `text` is the response |

`prompts` holds the prompts in force. These are all that the agent has been given in this session, without those for a context that it has left. Each has `id`, `title`, `source`, `lines`, `digest` and `text`, and where they are set `for`, `kind` and `rule`, so a rule can be tied to the instruction it enforces. `context` is the agent's own, as in `{"stage": ["release"], "role": ["builder"]}`:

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
- With `"outcome": "unchecked"`, the verifier could not judge the step, for the reason in `why`. Then the [`unavailable` setting](settings.md#when-the-verifier-gives-no-answer) applies. The verifier is asked again at the next step, however often this happens.

Any other exit code than 0, an answer in any other form, or none in time counts as unavailable, never as a pass. `errors` names the checks that could not finish. Beside an `ask` or a `warn` they are told with the findings, and with `unavailable = "deny"` the step is held back. An `allow` or a `"nothing"` beside them counts as unavailable. An `ask` or a `deny` holds whatever else is wrong with the answer, also when the command hangs after it. After a `deny`, `prepend --json` and MCP still return the text, beside the decision that says not to use it.
