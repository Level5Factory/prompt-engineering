# How we measure quality, and how it gets better

Besides what the [README](../README.md) promises, the tool should save tokens in the long run. Most of that should come from work that is right the first time, and so from an agent that has the instruction it needs. That is still an [assumption](#what-we-still-only-assume), so we measure both what the tool finds and what it costs.

Once a month an agent looks at the state of the art, at our own work and at these numbers. It is started by a scheduled task, and anybody can start one by hand. That takes [one round with limits](#a-round), and the report goes into [`reviews/`](reviews/). The first is of [December 2026](reviews/2026-12.md).

## What we measure

| Question | Measure | Where | Alarm |
| --- | --- | --- | --- |
| Does an agent get what it needs? | The share of the needed sections that the words of a message find, and the share of messages that get all of them | [`test_choosing.py`](../tests/test_choosing.py) | A test fails when a share changes by more than one point |
| Does it get what it doesn't need? | The share of the prompts given that are of use, and of the messages needing none that are left alone | The same | The same |
| What does it cost? | Characters that the tool adds to fixed sessions | [`test_efficiency.py`](../tests/test_efficiency.py) | The same, at 2% |
| Is anything lost, repeated or left in force? | Every session that a small project can have | [`test_every_session.py`](../tests/test_every_session.py) | Any fault |
| Does splitting keep every line? | Many texts, and 200 random ones | [`test_split.py`](../tests/test_split.py) | Any fault |
| Would the tests notice a fault? | Faults planted in the code, and how many of them a test finds | Step 1 of a round | One that no test finds |
| How well do we work? | Findings of the reviews that held back a merge, by the cheapest check that would have found them, and how many came from mending an earlier one | Step 3 of a round | A kind of fault that comes back |
| Does the agent's work get better? | Tasks done and rules kept, with the prompts and without | Not measured well enough yet | |

Two things need a person or a fresh agent: whether a newcomer can follow the guides, and whether a prompt that came was worth its place. How well a verifier checks isn't measured here.

## What is a fact, and what isn't

Reports, and pull requests that rest on evidence, mark each statement that a decision depends on:

- **Measured:** we ran it. Say on what, how often, and where the numbers are.
- **Read:** somebody else measured it. Link the source, not a summary of it, and say what it doesn't cover. Look for a source that says the opposite.
- **Inferred:** follows from the two above by our own reasoning or calculation. Say from what.
- **Assumed:** nobody has checked it. Say what would show that it's wrong.
- **Opinion:** a preference, or a judgement that can't be tested.

A measurement on few cases comes with the smallest difference it could have shown. "No difference found" doesn't mean that there is none.

## A round

What doesn't fit into these limits waits for the next round. They count what helper agents do too, and a round starts ten of those at most.

1. **What changed?** Look at the merged changes, the findings of their reviews, the numbers above and the open assumptions. Plant up to 20 faults in the code that changed, and count those that a test finds. If nothing changed and no assumption can be tested cheaply, write that in one line as `reviews/YEAR-MONTH.md` and stop here.
2. **The state of the art.** At most 30 searches, only for what is new since the last round. Open each source before you use it.
3. **Looking back.** Which new findings came up in reviews, and what is the cheapest check that would have found them? Choose at most two changes to how we work.
4. **One experiment**, or none, with its highest cost written down before it starts. Take the assumption whose answer would change the most and that fits. A trial with whole tasks doesn't fit: it needs a budget and a decision of its own.
5. **The report:** what was measured, read, inferred and assumed, what we decided and why. Whatever a test can hold goes into a test and not only into the report.

As soon as the [shared tools](https://github.com/Level5Factory/common-agent-infrastructure-operations) of this organisation have a review like this for all repositories, use that one, and keep here only what is special to prompteng.

## So that no effort is wasted

- **First write down what result would change the decision.** If none would, don't run it.
- **Take the cheapest method that can answer.** First calculate, then run a program over many cases, then try a small model on a few, and only then a trial with whole tasks. A model judges only what a program can't.
- **Start small and stop as planned.** The plan names the cost, and the result at which the experiment ends early.
- **When a third review of a pull request finds a fault in the same part, stop mending it case by case.** Take the part out, make it simpler, or test the whole kind of fault before the next push.
- **A mend covers the kind and not the case.** Its test varies what the reviewer found, because that example is only the one that happened to be seen.
- **The same thing isn't tried twice** without something new. The reports say what was tried and brought nothing.

## Which check for which part

| Part | Method | What it can't show |
| --- | --- | --- |
| What a session remembers | Try every row of events on the real code, for a small project | Faults that need a larger project, files or time |
| Splitting, settings and other texts that come in | Random texts, and a property that has to hold for each | Faults in texts of a kind that the random ones don't have |
| Choosing | Messages by somebody who hasn't seen the guide, and two readers who label them without each other | How the agent works with what it got |
| Cost | Calculate, and count on fixed sessions | What a real session looks like |
| What a model does | The same tasks with and without, several runs, compared task by task | Small differences, unless there are many tasks |

We don't write a separate formal model, for example in TLA+. The part that remembers is small enough to try all of it, and a model beside the code can say something else than the code does without anybody noticing. This holds for as long as that part stays small.

## What we still only assume

| Assumption | What speaks for it or against it | What would decide it |
| --- | --- | --- |
| An agent works better with prompts chosen for each message than with the whole file | One study found [no measurable difference](reviews/2026-12.md#what-others-have-found) between a whole file and parts read on demand, but could show only a very large one | 120 to 200 tasks, which could show a difference of about ten points, with the whole file, chosen prompts, random prompts of the same length, and none |
| Rules have to be given again after a compaction | For it: one study, with an open model. Not tested with others | The same tasks with and without, across a compaction |
| Rules have to be given again after ten messages | For it: two studies in which rules were broken more often later on. Against it: our pilot saw no forgetting in short sessions | Sessions ten times as long |
| Example messages written beside each section make words find more | For it: our measurement, on two invented guides. Studies disagree | The same on messages that agents really got |
