---
id: processes-splitting
type: process
title: Splitting a file into prompts
description: Where split cuts a file, what it leaves out, how titles and ids come about, and what a second split keeps.
tags: [split, library]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-22T14:55:22.155Z
sources:
  - id: openwiki-source-fc592d0a73fc791f08d87038
    resource: repo://src/prompteng/cli.py
  - id: openwiki-source-6a337467c611e1c588a6d4bb
    resource: repo://src/prompteng/context.py
  - id: openwiki-source-f4e9235c8431f74a3bdca61b
    resource: repo://src/prompteng/library.py
  - id: openwiki-source-fce9125fd5f95e9127559bd7
    resource: repo://src/prompteng/split.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T14:55:22.155Z" }
---

# Splitting a file into prompts

`prompteng split` turns one Markdown file, the source, into a folder of prompts. `split_text` makes the prompts in memory, `plan` compares them with the folder, and `apply` writes what differs and deletes what is gone. With `--check` nothing is changed, and the command ends with 1 if a prompt is out of date or no longer in the source.

Each split has a name: `--name`, or else the file's name without its ending, in lower case and with hyphens for all but letters and digits. The prompts are in the folder of that name in the library, such as `prompts/handbook/`.

## Where it cuts

`split.py` reads the source line by line, without a Markdown parser, and finds a tree of sections. A section starts at:

- a heading that is written with `#`. One that is underlined is not seen;
- a paragraph that opens with a bold label, such as `**Branches.**`. Any bold words at its start count, as in `**Never** push`. It needs an empty line above it, also below a heading, or another such label right above;
- a list item that opens with a bold label, if every item of that list does and they have on average at least a tenth of `--max` characters. A list of names with a few words each is not divided this way, and neither are numbered steps inside an item;
- the text that goes on after a list that was divided at its labels. It keeps the title of the section around the list. Without an empty line above it, it belongs to the last item instead.

A section goes on until the next one of the same or a higher level, and a label is below every heading. So a plain paragraph after a labelled one belongs to that label, and gets its title if it is cut off.

A section becomes one prompt if it has at most `--max` characters (2,000 unless you say otherwise) and nothing below it has settings of its own. If not, its own text is packed into pieces of up to that size, and each section below it is treated in the same way.

These pieces are made of blocks: paragraphs, list items, tables and fenced code. A heading, a label alone on its line and words that end with a colon stay with the block after them, unless that starts a section of its own. Of a block that is too long, only a list item can be divided: at the items inside it, at its own paragraphs after those, and at all of its own paragraphs if it begins its section or is the first item inside a divided one. What is still longer than `--max` is kept whole, and the command says so.

## What is in no prompt's text

A line is never reworded, and never in two prompts. Three things are in no text:

- **A heading with no text of its own**, when its section is divided at what follows. Its words are in the titles of the prompts below it.
- **A comment with settings**, unless it is in fenced code. In a code block that is only indented it still counts. Its line is blanked and not removed, so that `lines` in a prompt still points to the right lines of the source.
- **The settings at the top of a skill or rule file.** A block between two `---` lines counts as that only if it has a name such files use, such as `description:`. The command says which lines it left out.

## Titles and ids

A title is made of the headings and bold labels above the text, joined by ` > `. Where there is none, as before the first heading, the name of the split stands in for it.

When a list is divided, the words that introduce it and end with a colon go into the title of each part that is cut off from them. Without them, an item under "Never do these:" would say the opposite of what was meant. That still happens in two cases, which are known faults. Bold words at the start are lost if they do not start a section, as in `**Never** do these:` right below a heading. And items that go on after a divided inner list get none of the words. Of a long introduction only the last sentences go in, up to 200 characters, or the last one alone if it is longer.

An id is the name of the split and the nearest heading or label, as in `handbook/branches`. If two are the same, the second gets `-2`. So an id belongs to a place and not to a text: a new section of the same name further up moves the ids on. Code that has to know a text again also compares its `digest`.

## Settings above a heading

[docs/context.md](../../docs/context.md#2-say-what-each-section-is-for) says what a comment can hold and what a section takes over from the one above. In the code:

- A line that begins with `<!-- prompt:` and cannot be used is refused with its number, so that a slip does not go unseen. A comment that begins in another way, such as one without the colon, is not recognised and stays in the text.
- `Settings.over` lays the settings of a section over those of the one above, name by name. A setting can be replaced and not taken back, and `always` not even replaced.
- If a source has one such comment, each of its prompts gets the field `from_source`, with a digest of its settings. By that the next split sees what somebody has set by hand in the prompt. It does not keep it, and says what it was.

## Splitting again

Where the source has no such comments, somebody can set `when`, `always` or another setting by hand in a prompt's file, and the next split keeps that. These settings follow the text: first to the same text under the same id, then to the same text under another id. If the old text is nowhere in the source any more, they stay with the id. What finds no place is dropped, and the command says so. A mark from `--always` counts as set by hand from then on.

The `digest` in a prompt's file shows whether its text was edited there. Then the whole split is refused, and nothing is written or deleted, until the same edit is in the source or you pass `--force`.

A folder holds the prompts of one source, and knows it by its path. Two sources with the same file name need a `--name` for one of them. Other Markdown files in the folder stay.

Take care when a source is moved or renamed:

- If the split keeps its name, from the file or from `--name`, the source counts as another one. The split is refused, even with `--force`, until `source` is changed in the prompts' files or their folder is deleted.
- If the split gets another name, it writes a new folder and says nothing about the old one. Delete that one, or its prompts stay in use beside the new ones.

## Reading the files back

`load` reads the project's own folder and the shared ones. One prompt that cannot be read stops all of it, and no prompt comes until that is put right. This is so for an unknown field, for one that is missing although every prompt has it, for one of the wrong type, and for two prompts with the same id.

Two functions answer questions that look alike:

- `is_prompt`: is this file meant as a prompt? It is if it starts with `+++` or has a `digest` line near its top. So a damaged prompt is reported and not passed over, and a README beside the prompts is left alone.
- `holds_prompts`: does this folder belong to prompteng, or to another tool that also has a `prompts/` folder? A file in it has to have two of the fields that are ours. The hook of Claude Code finds projects by it, or by a `prompteng.toml`.
