# How we measure quality

Besides what the [README](../README.md) promises, the tool should save tokens in the long run. Most of that should come from work that is right the first time, and so from an agent that has the instruction it needs. That is still an [assumption](#what-we-still-only-assume), so we measure both what the tool finds and what it costs.

What these measures showed, and what others have found, is in [`reviews/`](reviews/), first for [December 2026](reviews/2026-12.md).

## What we measure

| Question | Measure | Where | Alarm |
| --- | --- | --- | --- |
| Does an agent get what it needs? | The share of the needed sections that the words of a message find, and the share of messages that get all of them | [`test_choosing.py`](../tests/test_choosing.py) | A test fails when a share changes by more than one point |
| Does it get what it doesn't need? | The share of the prompts given that are of use, and of the messages needing none that are left alone | The same | The same |
| What does it cost? | Characters that the tool adds to fixed sessions | [`test_efficiency.py`](../tests/test_efficiency.py) | The same, at 2% |
| How long does each step wait? | What Python has to load for a hook. That was 64 of its 66 ms without a verifier, as the median of 20 calls each with Python 3.13 on Linux. A verifier's own time comes on top | The same | Any module that is not Python's own, or one that takes long |
| Is anything lost, repeated or left in force? | Every session that a small project can have | [`test_every_session.py`](../tests/test_every_session.py) | Any fault |
| Does splitting keep every line? | Many texts, and 200 random ones | [`test_split.py`](../tests/test_split.py) | Any fault |
| Does a "Never do these:" stay with its lines, does what comes fit the budget, and does a longer session hold? | Random guides, budgets and sessions | [`test_random.py`](../tests/test_random.py) | Any fault |
| Would the tests notice a fault? | Faults planted in the code, and how many of them a test finds | By hand, last in [December 2026](reviews/2026-12.md#sessions) | One that no test finds |
| Does the agent's work get better? | Tasks done and rules kept, with the prompts and without | Not measured well enough yet | |

Two things need a person or a fresh agent: whether a newcomer can follow the guides, and whether a prompt that came was worth its place. How well a verifier checks isn't measured here.

## What is a fact, and what isn't

Reports, and pull requests that rest on evidence, use the words of the [shared guide](https://github.com/Level5Factory/common-agent-infrastructure-operations/blob/main/docs/improving.md#say-what-is-a-fact): fact, inference, assumption and opinion. Here a fact is one of two, because they don't weigh the same:

- **Measured:** we ran it. Say on what, how often, and where the numbers are. If the cases were few, say how small a difference they could have shown: "no difference found" doesn't mean that there is none.
- **Read:** somebody else measured it. Link the source, not a summary of it, and say what it doesn't cover. Look for a source that says the opposite.

The reports mark an inference as **inferred**, and an assumption as **assumed**.

## Which check for which part

The shared guide says [how to compare alternatives](https://github.com/Level5Factory/common-agent-infrastructure-operations/blob/main/docs/improving.md#choose-between-alternatives), [how to choose a check](https://github.com/Level5Factory/common-agent-infrastructure-operations/blob/main/docs/improving.md#choose-how-to-prove-it), [when to stop](https://github.com/Level5Factory/common-agent-infrastructure-operations/blob/main/docs/improving.md#know-when-to-stop), and [what to do when faults keep coming up in the same place](https://github.com/Level5Factory/common-agent-infrastructure-operations/blob/main/docs/improving.md#the-third-time). For this tool:

| Part | Method | What it can't show |
| --- | --- | --- |
| What a session remembers | Try every row of events on the real code, for a small project, and random rows for what lies outside | Faults that need time, or that the random rows happen to miss |
| Splitting, settings and other texts that come in | Random texts, and a property that has to hold for each | Faults in texts of a kind that the random ones don't have |
| Choosing | Messages by somebody who hasn't seen the guide, and two readers who label them without each other | How the agent works with what it got |
| Cost | Calculate, and count on fixed sessions | What a real session looks like |
| What a model does | The same tasks with and without, several runs, compared task by task | Small differences, unless there are many tasks |

For a question about choosing or about a model, take the cheapest way that can answer it. First calculate, then run a program over many cases, then try a small model on a few, and only then a trial with whole tasks. A model judges only what a program can't. The [reports](reviews/) say what was tried and brought nothing.

We don't write a separate formal model, for example in TLA+. The part that remembers is small enough to try all of it, and a model beside the code can say something else than the code does without anybody noticing. This holds for as long as that part stays small.

## What we still only assume

| Assumption | What speaks for it or against it | What would decide it |
| --- | --- | --- |
| An agent works better with prompts chosen for each message than with the whole file | One study found [no measurable difference](reviews/2026-12.md#what-others-have-found) between a whole file and parts read on demand, but could show only a very large one | 120 to 200 tasks, which could show a difference of about ten points, with the whole file, chosen prompts, random prompts of the same length, and none |
| Rules have to be given again after a compaction | For it: one study, with an open model. Not tested with others | The same tasks with and without, across a compaction |
| Rules have to be given again after ten messages | For it: two studies in which rules were broken more often later on. Our pilot was too short and too small to say | Sessions ten times as long |
| Example messages written beside each section make words find more | For it: our measurement, on two invented guides. Studies disagree | The same on messages that agents really got |
