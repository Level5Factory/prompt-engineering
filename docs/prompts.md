# The prompts

Each prompt is a Markdown file in `prompts/`, to be committed with your project:

```text
+++
id = "handbook/branches"
title = "Working on the booking service > Git > Branches"
when = []
always = false
source = "handbook.md"
lines = [12, 12]
digest = "…"
+++

**Branches.** Work on a branch named after the issue. …
```

## When a prompt is chosen

It goes in front of a message when one of these holds:

- it is marked `always`;
- it is for the [context](context.md) that the agent works in, such as `for = { stage = ["release"], role = ["builder"] }`. One that is for another context stays out, whatever the message says;
- one of its `when` phrases is in the message. Use this for words the prompt itself does not contain, such as `when = ["site is down"]`, or for a line that names the stage of the work, such as `when = ["PHASE: release"]`;
- it shares telling words with the message: two or more, or one that is in its nearest heading or label. The words of its `like` messages count too. Those are examples of what it is for, in other words than its own, such as `like = ["customers can't log in", "the page loads forever"]`. No agent is shown them.

Those of the first two kinds should fit the budget together. When they do not, you are warned which one was left out.

An agent keeps what it was given, so a later message only names what applies again, until ten messages have passed. `--use` always gives the text, on top of the budget.

An agent that has read the list can also choose for itself, with `prompteng prepend --use ID` or the `ids` of `prepend_prompts`.

Words are a rough guide: they miss a prompt that says the same thing in other words. In [two invented organisations](../tests/test_choosing.py) they brought in 53% of the sections that the messages needed, and 60% with six example messages for each section. An agent can [write those for you](adopting.md#set-it-up). So mark what an agent must never miss as `always`, or say which context it is for, and add a `when` phrase where a message uses words of its own.

## Change the source, not the prompts

Run `prompteng split` again after an edit: it keeps the settings you made in the prompts, unless the source has its own above its headings, and refuses to overwrite a prompt that was edited by hand. If the file was moved and kept its name, its prompts pass to the new place. Other Markdown files in the folder are left alone. In CI, `prompteng split --check` fails when any of the prompts are out of date. Without a file name, `split` goes through every file that was split before, each with the size it was given.
