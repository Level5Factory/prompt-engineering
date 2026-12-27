---
id: processes-splitting
type: process
title: Splitting a file into prompts
description: Where split cuts a file, what it leaves out, how titles and ids come about, and what a second split keeps.
tags: [split, library]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-27T13:41:48.379Z
sources:
  - id: openwiki-source-fc592d0a73fc791f08d87038
    resource: repo://src/prompteng/cli.py
  - id: openwiki-source-6a337467c611e1c588a6d4bb
    resource: repo://src/prompteng/context.py
  - id: openwiki-source-f4e9235c8431f74a3bdca61b
    resource: repo://src/prompteng/library.py
  - id: openwiki-source-fce9125fd5f95e9127559bd7
    resource: repo://src/prompteng/split.py
generated: { by: "coding-agent/openwiki-0.11.0", at: "2026-12-22T21:39:45.405Z" }
---

# Splitting a file into prompts

`prompteng split` turns one Markdown file, the source, into a folder of prompts. `split_text` makes the prompts in memory, `plan` compares them with the folder, and `apply` writes what differs and deletes what is gone. With `--check` nothing is changed, and the command ends with 1 if a prompt is out of date, in the wrong place or no longer in the source.

Without a file name, the command goes through every source that the prompts in the project's own folder name. If there are no prompts at all, `--check` ends with 1 too, because somebody may have deleted them.

Each split has a name: `--name`, or else the file's name without its ending, in lower case and with hyphens for all but letters and digits. The prompts are in the folder of that name in the library, such as `prompts/handbook/`. A source that is split under two names has its texts there twice, and no command says so.

## Where it cuts

`split.py` reads the source line by line, without a Markdown parser, and finds a tree of sections. A section starts at:

- a heading that is written with `#` at the very start of a line. One that is underlined, or that has a space before the `#`, is not seen;
- a paragraph that opens with a bold label, such as `**Branches.**`. Any bold words at its start count, as in `**Never** push`. It needs an empty line above it, also below a heading, or another such label right above;
- a list item that opens with a bold label, if every item of that list does and they have on average at least a tenth of `--max` characters. A list of names with a few words each is not divided this way, and neither are numbered steps inside an item;
- the text that goes on after a list that was divided at its labels. It keeps the title of the section around the list. It needs an empty line above it, or else it belongs to the last item. Only the next item of an outer list needs none.

A section goes on until the next one of the same or a higher level, and a label is below every heading. So a plain paragraph after a labelled one belongs to that label, and gets its title if it is cut off. That is so on purpose, also after a list under `**Never** do these:`. The [guide](../../docs/adopting.md#set-it-up) says to give such a paragraph a label of its own.

A section becomes one prompt if it has at most `--max` characters and nothing below it has settings of its own. Without `--max`, the size is that of the last split, which each prompt has in its field `max`. A prompt without that field counts as split at the usual 2,000. A section that does not become one prompt has its own text packed into pieces of up to `--max` characters, and each section below it is treated in the same way. A new piece also begins where the words that introduce a list and are in the title of the last piece no longer hold, so that what follows the list does not come under them. The text after a list that was divided at its bold labels is a section of its own, so it begins a new piece as well, even if it would still fit into the last one. If no words with a colon introduce a list, and it was divided between its items, the text after it can share a piece with the last of them.

These pieces are made of blocks: paragraphs, list items, tables and fenced code. A heading, a label alone on its line and words that end with a colon stay with the block after them, unless that starts a section of its own. A comment between the two does not part them. They can be cut off from a list item below them, though: if it has a larger indent and they are too long together, or if they stand inside a list item that is divided. Of a block that is too long, only a list item can be divided: at the items inside it, at its own paragraphs after those, and at all of its own paragraphs if its line is the first one of its section or if it is the first item inside a divided one. What is still longer than `--max` is kept whole, and the command says so.

## What is in no prompt's text

A line is never reworded, and never in two prompts. Three things are in no text:

- **A heading with no text of its own**, when its section is divided at what follows. Its words are in the titles of the prompts below it.
- **A comment with settings**, unless it is in fenced code. In a code block that is only indented it still counts. Its line is blanked and not removed, so that `lines` in a prompt still points to the right lines of the source.
- **The settings at the top of a skill or rule file.** A block between two `---` lines counts as that only if it has a name such files use, such as `description:`. The command says which lines it left out.

Any other comment stays in the text. If `<!--` begins a line and `-->` comes on a later one, the lines are read like fenced code: nothing in them is a heading, a label or a list item. A comment that begins behind other words, or never ends, is read as plain text.

## Titles and ids

A title is made of the headings and bold labels above the text, joined by ` > `. Where there is none, as before the first heading, the name of the split stands in for it.

When a list is divided, the words that introduce it and end with a colon go into the title of each part that is cut off from them. Without them, an item under "Never do these:" would say the opposite of what was meant. That is why `_leads` looks for these words from where the text of the section began, also for what comes after a divided inner list, or after a paragraph inside an item. Fenced code right below such words gets them too, and so does more code or a list right after that code.

Words can also introduce a group that has words of its own, as in "Never do these:" and then "In production:". The items of that group get both, but only if the first words forbid something (`_FORBIDS`) and nothing but comments and other such words stands between them and the group. A later group gets only its own words, and headings and labelled paragraphs get none, because nothing tells how far the first words reach. The guide says to repeat the "never" there.

Two more things decide which words reach a list:

- **What stands between.** If a paragraph that is in no item and introduces nothing parts the words from the list, they do not reach it.
- **An empty line above the words.** Without one, Markdown takes them for a part of the last item of the list before. If "Never do these:" stands right under the item "Count the rows." of a list "Do these:", what is cut off below has "Do these: > Count the rows. Never do these:" in its title. The [guide](../../docs/adopting.md#set-it-up) asks for the empty line.

How deep a paragraph or an item is indented says what is inside what (`_depths`). The first line of a paragraph tells that, because in an item the text may go on without an indent. In `- Count the rows.` the text begins two spaces in, so this is what a paragraph below it is:

| Spaces before it | What it is |
| --- | --- |
| 0 | Outside of the item |
| 1 | Still in the item, although Markdown ends the list there |
| 2 to 5 | In the item |
| 6 or more | Code in the item |

In `1. Count the rows.` the text begins three spaces in, so there the four rows are 0, then 1 or 2, then 3 to 6, and then 7 or more. Outside of items, up to three spaces mean nothing, and four make it code, unless a later line of the same paragraph has fewer than four.

Code that is only indented is cut like paragraphs, at its empty lines, and only its first part stays with the words above it. The rest can say the opposite, which is a known fault. So put code between fences.

Two more cases can go wrong:

- A paragraph as in the second row of the table counts as a part of the item, so the words above the list also reach the items after it. This difference from Markdown is on purpose, because a lost "never" would be worse. But if such a paragraph introduces something at the level of the bullet itself, its own words do not reach what is cut off from them. This is a known fault. If "Delete the table." is cut off from the rest here, it gets "Do these:" into its title instead of "Never do these:", because of the space before "Never":

  ```markdown
  Do these:

  - Count the rows.

   Never do these:

  - Push at night.
  - Delete the table.
  ```

- If an item, or a paragraph in it, goes on no further in than the item's bullet and ends with a colon, and only code stands below these words, the items after it get them too, and can say the opposite. This is a known fault as well. If "Run the tests." is cut off from the rest here, it gets "You must never run this:" into its title, and it would not with two spaces before "run":

  ````markdown
  - You must never
  run this:

    ```
    drop table users
    ```

  - Run the tests.
  ````

Of a long introduction only the last sentences go in, up to 200 characters, or the last one alone if it is longer.

An id is the name of the split and the nearest heading or label, as in `handbook/branches`. If two are the same, the second gets `-2`. So an id belongs to a place and not to a text: a new section of the same name further up moves the ids on. Code that has to know a text again also compares its `digest`.

## Settings above a heading

[docs/context.md](../../docs/context.md#2-say-what-each-section-is-for) says what a comment can hold and what a section takes over from the one above. In the code:

- A line that begins with `<!-- prompt:` and cannot be used is refused with its number, so that a slip does not go unseen. So is one inside a comment of several lines. A comment that begins in another way, such as one without the colon, is not recognised and stays in the text.
- `Settings.over` lays the settings of a section over those of the one above, name by name. A setting can be replaced and not taken back, and `always` not even replaced.
- If a source has one such comment, each of its prompts gets the field `from_source`, with a digest of its settings. By that the next split sees what somebody has set by hand in the prompt. It does not keep it, and says what it was.

## Splitting again

Where the source has no such comments, somebody can set `when`, `always` or another setting by hand in a prompt's file, and the next split keeps that. These settings follow the text: first to the same text under the same id, then to the same text under another id. If the old text is nowhere in the source any more, they stay with the id. What finds no place is dropped, and the command says so. A mark from `--always` counts as set by hand from then on.

The `digest` in a prompt's file shows whether its text was edited there. Then the split of that source is refused, and nothing of it is written or deleted, until a new prompt has exactly the edited text or you pass `--force`. Without a file name, the sources before it are already written by then.

A folder holds the prompts of one source, and knows it by its path. Two sources with the same file name need a `--name` for one of them. Without it the second split is refused, and with `--force` it takes over the folder, with what was set by hand there. Other Markdown files in the folder stay. If one has the name that a prompt needs, the split is refused, also with `--force`.

The split also looks for its prompts in the other folders of the library, as somebody may have moved one:

- If the file is of this source, the source has a section for its id and still has its text, and no other file has that id, the split moves it back.
- If its text is another one, or if the file is of another source, the split is refused, also with `--force`, as long as this source has a section for its id. The file may come from a shared repository, whose source can have the same name.
- If the source has no section for its id, the split leaves the file. The command mentions it if it is of this source and its id begins with the name of the split. If it is of another source that is still there, and its id begins with the name of the split, the command refuses without `--force`, as for two sources with the same file name. It does so in `_split_one`, before `plan` looks at the files.
- If two files have the same id, and the source has a section for it, the split is refused, also if one of them is from another source. If both are files of this split in its own folder, it is refused even without such a section.

It knows its prompts by the path of the source in them. So if the source was moved as well, it takes the prompts in the other folder for those of another source, and is refused if the new source has a section for the id of one.

When a source is moved or renamed:

- If the split keeps its name, from the file or from `--name`, the prompts pass to the new path once the old one is gone. They keep the size and what was set by hand.
- If the split gets another name, it writes a new folder, at the usual size and without what was set by hand. It says that the old prompts are still in use. Delete their folder, or they come beside the new ones.
- As long as a prompt names a source that is gone, a split without a file name stops with an error.

## Reading the files back

`load` reads the project's own folder and the shared ones. One prompt that cannot be read stops all of it, and no prompt comes until that is put right. This is so for an unknown field, for one that is missing although every prompt has it, for one of the wrong type, for bytes that are not UTF-8, and for two prompts with the same id.

`split` does not read the shared folders. A prompt that cannot be read stops the split if it is in the folder that is to be written, or if no file name was given.

Two functions answer questions that look alike:

- `is_prompt`: is this file meant as a prompt? It is if one of its first three lines starts with `+++` or with one of the fields that every prompt has, such as `id = `. So a damaged prompt is reported and not passed over, also one that was saved as UTF-16, and a README beside the prompts is left alone, even one that explains these fields further down.
- `holds_prompts`: does this folder belong to prompteng, or to another tool that also has a `prompts/` folder? A file in it has to have two of the fields `digest`, `lines`, `source`, `always` and `when`. The hook of Claude Code finds projects by it, or by a `prompteng.toml`.
