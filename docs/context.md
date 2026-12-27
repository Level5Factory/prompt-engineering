# Give an agent what its place in the work needs

An agent that builds needs other instructions than one that reviews, and needs others again when a test fails. With contexts it gets the ones for its stage, role, task and situation, and no others. You choose the names: a support team can use `customer` and `channel` in the same way.

The example here is the [starter guide](../examples/playbook/playbook.md) of an invented booking service. Copy it and replace its text with yours. Its 5,700 characters become 21 prompts. A builder in the build stage gets four of them, about 1,600 characters.

## 1. Name your contexts

In `prompteng.toml`, each with the label of the line that gives it in a message:

```toml
[context]
stage = "STAGE"
role = "ROLE"
task = "TASK"
situation = { label = "SITUATION", within = ["stage", "role", "task"] }
```

`within` names what a value belongs to: when the stage, the role or the task becomes another one, the situation ends with it, unless it is given again. So nobody goes on with the instructions for a failure that is over. An empty label means that no line of a message gives it. Names are in lower case, and one that is not listed here is refused in the comments below, on the command line and over MCP, so a slip does not go unseen.

## 2. Say what each section is for

Put one comment right above a heading of your guide:

```markdown
<!-- prompt: role=reviewer kind=guardrail -->
## Reviewer

- Read and run everything. Change nothing outside `reviews/`.
```

| Setting | Meaning |
| --- | --- |
| `stage=release` | For this stage and everything below it, such as `release.notes`, and for no other |
| `role=builder,reviewer` | For either of them, as with `role=builder role=reviewer`. With several names, all have to fit |
| `always` | With the first message, whatever it says. Next to a context: also while that context is not known |
| `when="ship it"` | When a message says this. Can be repeated. Next to a context: also while that context is not known |
| `like="the page loads forever"` | An example of a message that it is for, in words that the text does not have. Can be repeated. The words help to find it, and no agent is shown them. Next to a context it changes nothing |
| `kind=guardrail` | A word of your own that tells the agent and the verifier what sort of text this is |
| `rule="pack/rule-id"` | The verifier's rule that checks it, if there is one |

A section below takes over the settings of the one above it. It can give them other values, but cannot remove one. `always` cannot even be changed below, so give it to the sections that need it. A value with spaces needs quotes. The comment is removed from the prompt.

Then run `prompteng split` as usual. If a file has such comments, they decide everything. What you set by hand in its prompts is not kept, and `split` says what it was. `split --always` is refused for such a file.

## 3. Give the context

- **In a message**, by lines at its very top. The first line has to be one of them, and lines such as `BUDGET: 5` may stand between them. What follows ` - ` or stands in brackets is for people:

  ```text
  STAGE: build - second round
  ROLE: builder

  Add the refund button.
  ```

  They end at the first line of any other form. What is below does not count, so a text that somebody pasted there cannot change an agent's role.

  If a program hands your messages over in markup, [say where your own words are](adopting.md#when-a-program-wraps-the-messages). Until then no line of a message that begins with a tag counts.

  A message that comes from outside as a whole, such as one of a customer, could still begin with `ROLE:`. Where a program passes such messages on, leave the labels in `[context]` empty, as in `role = ""`, and give the context in one of the ways below.

- **On the command line**: `prompteng prepend -c stage=build -c role=builder 'Add the refund button.'`, or `prompteng show -c stage=review --session NAME` when the stage changes without a message.
- **Over MCP**: `prepend_prompts` with `context={"stage": "build"}`.

A value is a short name. On a line of a message it is cut after 100 characters, so write the task itself below those lines. `-c` and MCP refuse a longer one.

Say only what changes. The rest stays, so a new stage keeps the role, except for what you put `within` something that changes. An empty value, as in `-c situation=`, ends one. Several values, as in `-c role=builder,reviewer`, hold together.

## What the agent gets

1. The prompts marked `always`, then those for its context, from the general to the special.
2. Then those that the words of the message bring in. A prompt for another context stays out, whatever the message says. While the context is not known, a prompt that is for one comes only by a `when` phrase or by `always`, and after it has ended only by a phrase.
3. **Each prompt once.** The agent still has what it was given, so later messages only say that it still applies, which prompts no longer do, and which do again. After Claude Code has compacted the conversation, what applies is given again at once, and in other agents [as soon as they allow it](agents.md#what-works-where). It is also given again after ten messages, and with the next message if the last one may not have reached the agent, as when you interrupt it at once or another plugin holds the message back. Such a message still changes the context, and the next one says again which prompts ended with that and which apply again. Over MCP every call returns the texts, unless the agent says with `kept` that it still has the earlier ones.
4. A value that no prompt is for is reported, with the values that there are, to the agent and to you.

`budget` still holds. If what the context needs does not fit, you are warned, and the agent is told what is missing and to read it before it goes on.

## What an agent may need

More kinds of text do not make a prompt longer, because each comes only where it applies. These are in the starter guide:

| The agent needs to know | Usually depends on | `kind` in the example |
| --- | --- | --- |
| The goal, and when it is reached | stage | |
| What it gets, what it gives, and in what form | stage | |
| What it may use and where it may write | role | `guardrail` |
| What it must never do | nothing (`always`), role or task | `guardrail` |
| How to handle personal and secret data | words in the message | `guardrail` |
| What to check before it says that it is done | stage and role | `check` |
| What to do when something fails, and when to stop trying | situation | `recovery` |
| When to ask a person, and how | situation, and one line for `always` | `ask` |
| What to do when time or tokens run out | situation | `budget` |
| What the next agent needs from it | situation | `handover` |
| How code, commits and texts are written here | words in the message | |
| What a good result looks like | role | `example` |

Three habits keep it small:

- One section for one context. Two contexts in one section bring half of it for nothing.
- Little under `always`: what must hold at every moment, in a few lines.
- No repetition. If the stage says it, the role need not.

## Guidance is not verification

A section of `kind=check` tells the agent what to check. Nothing here checks that it did, and nothing counts it as verified. What the verifier tests is in the verifier's own settings. `rule` connects the two: the verifier is told the context and the prompts in force with their rules, so that a finding can point to the instruction behind it.

The same goes for guardrails. A prompt asks, and a permission or a verifier prevents. Use both where it matters.

## One session for each agent

- Give each agent its own `--session`, or over MCP its own `agent`. Two that share one would change each other's stage and role.
- Let the program that starts an agent set its role, not the agent. An agent that can run commands can still change it, and then the guardrails of that role no longer apply. Your verifier is told the context with every event, so it can refuse a role that this session should not have.
- Let a reviewer start in a new session. In the session of the builder it would still have the builder's reasoning in front of it.
- A subagent of Claude Code begins without prompts. Put this into its definition: ``Run `prompteng show -c role=reviewer --session NEW-NAME` first, and follow what it prints.`` The verifier is still told the prompts of the session that started it.

## From a file that a program reads

Your stages and roles may already be in a structured file, such as YAML. Then do not write them a second time. Let a script of yours write the guide from it, with the comments above the headings, and split that. In your CI, run the script again and compare, beside `prompteng split --check`, so that neither falls behind.
