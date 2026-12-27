# Settings

The file is `prompteng.toml`, in your project's folder. All of it is optional:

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
keep = ["DATABASE_URL"]     # variables it needs although they look like a secret
```

More on [`[context]`](context.md), on [`[message]`](adopting.md#when-a-program-wraps-the-messages) and on [`[verifier]`](verifier.md) is in guides of their own.

## When the verifier gives no answer

With `"allow"`, a verifier that gives no answer three times in a row is left alone until your next message. You are told, and so is the agent, which passes it on where its program does not show you such notes.

With `"deny"`, a step that cannot be verified is held back. That is also so while a slip keeps `prompteng.toml` from being read, if a line of it says `"deny"` or gives `unavailable` any other value than `"allow"`.

During a session, a verifier can go missing: the repository was moved, or the settings are not in the branch that was checked out. With `"allow"` you are told with each message and at the end of each turn. With `"deny"` every step is held back. Both end when the settings are there again, or when you end the session and resume it. The agent is told why it is held back and that it has to come to you, but not how to go on without the checks, because an agent that is told a way around a refusal may take it. The same holds for a verifier that waits for your approval, [in every agent but Claude Code](agents.md#which-verifiers-run) or [below the folder of the session](connect.md#claude-code).

## What is stored

For a named session, the prompts it was given, its context, how often in a row the verifier gave no answer, what you were told about steps that are not checked, the names of the repositories that were there when it began, which of them the agent works in, and the folders that had a verifier, in `~/.local/state/prompteng/` (or under `XDG_STATE_HOME`). Messages, responses and actions are not stored. A file unused for 30 days is removed when a session starts.

[An agent that can't be told something at once](agents.md#what-works-where) is told with its next step. Until then that text is stored there too: prompts, or what the verifier found, which can quote a response or an action. It is removed once the agent has had it. What was found in the last response of a session that you never go on with is removed with the other files of that session.
