# Prompts for a lifecycle

[Agentic Lifecycle](https://github.com/Level5Factory/agentic-lifecycle) describes the steps, roles, gates and failures of a project in one file, `lifecycle.yaml`. An agent that reads all of it takes in about 20,000 tokens, most of them about other steps and roles. [`guide.py`](guide.py) turns that file into a guide for prompteng, so that each agent gets the part for its step, its role and its situation.

## Use it

In the project that follows the lifecycle, with a copy of `guide.py` and of [`prompteng.toml`](prompteng.toml) (`pip install pyyaml` first):

```sh
python guide.py governance/lifecycle.yaml docs/lifecycle-guide.md
prompteng split docs/lifecycle-guide.md --name lifecycle --max 4000
prompteng prepend 'ACTIVE_NODE: 2.3.1 - Implementation
ROLE_ASSIGNMENT: Builder (lead)

Implement TKT-014.'
```

The first two lines of that message are those that the lifecycle's own header begins with. When something fails, the agent or the program that runs it says so: `prompteng show -c situation=Class_B_Gate_Failure.attempt_1 --session NAME`.

Once `autonomy_matrix.yaml` is signed, add `--permissions governance/autonomy_matrix.yaml`, so that the tools and paths are your project's own.

In CI, these fail when `lifecycle.yaml` or the guide has changed and the prompts have not:

```sh
python guide.py governance/lifecycle.yaml docs/lifecycle-guide.md --check
prompteng split docs/lifecycle-guide.md --name lifecycle --max 4000 --check
```

## What goes where

| In `lifecycle.yaml` | Comes with |
| --- | --- |
| The six global rules, how to start a step, how to go on, the four classes of failure | every agent, once |
| A step's inputs, outputs, exit gate and next steps | the step |
| A role's boundaries, tools and paths | the role |
| What a role does in a step, and whether it leads, reviews or decides | the step and the role |
| How to decide and record a gate | the roles that decide, at those steps |
| The form of each file | those who write it, at the steps that produce it |
| Retries, limits and whom to escalate to | the class of failure, and the step |

`guide.py` lists what does not say clearly where it applies. Such a line is never dropped: it comes with the role at every step.

## Measured

With version 2.0.0 of the lifecycle (79,381 characters), for the 65 pairs of a step and a role that takes part in it. A token is counted as four characters, which is an estimate.

| | Characters, median | Range | Tokens, about |
| --- | --- | --- | --- |
| The first step of an agent | 7,061 | 4,793 to 10,121 | 1,800 |
| Each later step in the same session | 1,752 | 903 to 4,754 | 440 |
| A failure on top, at step 2.3.1 as the Builder | 1,548 | 1,125 to 1,793 | 390 |
| The whole file | 79,381 | | 19,800 |

Claude Code takes up to 8,500 characters at once. For 11 of the 65 pairs the last pieces, usually the form of a file, do not fit into a first message. The agent is told which ones and how to read them.

The role prompts in `lifecycle.yaml` have about 3,400 characters each. They are shorter than a first step here because they refer to the forms, the routes and the rules instead of giving them.
