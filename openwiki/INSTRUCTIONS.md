---
type: guide
id: instructions
title: How this wiki is written
description: The brief for whoever updates this wiki, a person or an agent. It says what to cover and what to leave out.
tags: [documentation]
provenance:
  source: primary
---

# How this wiki is written

This is the brief for whoever updates this wiki. An agent writes it with [OpenWiki](https://github.com/langchain-ai/openwiki). The formats and the steps are the same in all of Level5Factory's repositories, and [their guide](https://github.com/Level5Factory/common-agent-infrastructure-operations/blob/main/docs/documentation.md) describes them.

## What to cover

- How the code works inside, for somebody who has to change it or find out why it did what it did.
- The reasons behind a rule in the code, where a reader would otherwise take it for a mistake.
- What is easy to get wrong in a change, and which test would notice.

## What to leave out

- How to use the tool. The README and the guides in `docs/` say that. Link to them.
- The rules in `AGENTS.md`. Link to them.
- What concerns another repository, such as how agent-verifier decides. Link to that repository.
- Anything from a repository that uses the tool. Examples are invented.
- Full lists of files or functions. A short table that leads to a page, or to the places that a change has to reach, may stay.

## Rules for an update

- Update the wiki once a week or after a larger change, and not with each pull request. `wiki.py due` from [the same guide](https://github.com/Level5Factory/common-agent-infrastructure-operations/blob/main/docs/documentation.md#keep-the-wiki-true) says whether it is due, and what to do then.
- Always use OpenWiki's update. Its init deletes everything here except this file.
- Never change the `id` of a page, or the `namespace` in `manifest.ai-xf.yaml`. Other wikis link by them.
- Before a merge, let an agent that did not write the change read it against the code.
- Where the code does what it should not, say that it is a known fault, and cite its lines for that. `wiki.py due` then names the statement once somebody has mended it.
- Write in British English, in short sentences.
