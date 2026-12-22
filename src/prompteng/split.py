"""Break one large instruction file into small prompts, losing no line of it.

The text is never reworded. A heading's section stays whole while it fits, and
is otherwise divided at its subheadings, then at paragraphs and list items that
open with a bold label, then between paragraphs and list items.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from .context import ContextError, Settings, read_settings
from .library import SEPARATOR, LibraryError, Prompt, dump, is_prompt, load_file, topic

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_LABEL = re.compile(r"^(\*\*|__)(?=\S)(.+?)[.:,;]?\1")  # a paragraph's opening "**Name.**"
_LABEL_LEVEL = 7  # below every real heading
_ITEM_LEVEL = 8  # a list item with a label; its indent is added
_FENCE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?(`{3,}(?!.*`)|~{3,})")
_KEY = re.compile(r"""^["']?[\w.-]+["']?\s*:(\s|$)""")
_SETTING = re.compile(r"""^["']?(name|description|title|globs|paths|applyTo|alwaysApply)["']?\s*:(\s|$)""")
_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+")
_SETTINGS = re.compile(r"^\s*<!--\s*prompt:\s*(.*?)\s*-->\s*$")  # says what the section under it is for
_MEANT = re.compile(r"^\s*<!--\s*prompt\s*:", re.IGNORECASE)  # a slip in one of those must not go unseen
_COMMENT = re.compile(r"^\s*<!--.*-->\s*$")
_LINK = re.compile(r"\[([^\]]*)\]\([^)\s]*\)")
SIZE = 2000  # characters that a prompt should stay under
_LEAD = 200  # characters of an introduction that a title takes, or its last sentence if that is longer
_TOPIC = 10  # list items are topics of their own from this part of the limit on


@dataclass
class _Section:
    title: str
    level: int
    start: int  # indexes into the list of lines, end excluded
    end: int = 0
    children: list[_Section] = field(default_factory=list)
    resumed: bool = False  # the text of the section around a list, going on after it
    settings: Settings | None = None

    @property
    def divided(self) -> bool:
        """Whether something below has settings of its own, so that it cannot share a prompt."""
        return any(child.settings or child.divided for child in self.children)

    @property
    def own_end(self) -> int:
        return self.children[0].start if self.children else self.end


def _fenced(lines: list[str]) -> list[bool]:
    """Which lines belong to a code fence, its two markers included."""
    inside, marker, result = False, "", []
    for line in lines:
        match = _FENCE.match(line)
        if not inside and match:
            inside, marker = True, match[1]
            result.append(True)
        elif inside:
            result.append(True)
            closing = line.strip()
            if len(closing) >= len(marker) and set(closing) == {marker[0]}:
                inside = False
        else:
            result.append(False)
    return result


def front_matter(lines: list[str]) -> int:
    """How many lines at the top are a skill or rule file's own settings, which are no instructions.

    Text between two rules looks alike, so only a block with a setting we know is taken for one.
    """
    if not lines or lines[0].strip() != "---":
        return 0
    end = next((index for index, line in enumerate(lines[1:], 1) if line.strip() == "---"), 0)
    block = [line for line in lines[1:end] if line.strip() and not line.startswith("#")]
    return end + 1 if block and _KEY.match(block[0]) and any(_SETTING.match(line) for line in block) else 0


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _topics(lines: list[str], fenced: list[bool], start: int, least: int) -> dict[int, str]:
    """The label of each list item that is a topic of its own, by its line.

    That is so in a list where every item opens with a bold label and has, on average, `least`
    characters or more. A list of names with a few words each is better kept together, and so
    are the numbered steps inside an item.
    """
    found: dict[int, str] = {}
    lists: list[list[int]] = []  # the lists we are in, from the outermost, as their items' lines

    def close(end: int, indent: int) -> None:
        while lists and _indent(lines[lists[-1][0]]) >= indent:
            items = lists.pop()
            labels = [_LABEL.match(_ITEM.sub("", lines[item])) for item in items]
            steps = lines[items[0]][:1].isspace() and lines[items[0]].lstrip()[0].isdigit()
            if not steps and _size(lines, items[0], end) >= least * len(items):
                found.update({item: label[2] for item, label in zip(items, labels) if label and all(labels)})

    for index in range(start, len(lines)):
        line = lines[index]
        if not line.strip() or fenced[index] and index > start and fenced[index - 1]:
            continue
        if not fenced[index] and _ITEM.match(line):
            close(index, _indent(line) + 1)
            if lists and _indent(lines[lists[-1][0]]) == _indent(line):
                lists[-1].append(index)
            else:
                lists.append([index])
        elif index > start and not lines[index - 1].strip() or _HEADING.match(line):
            close(index, _indent(line))
    close(len(lines), 0)
    return found


def section_settings(lines: list[str], names: Iterable[str]) -> dict[int, tuple[int, Settings]]:
    """The settings in the comments of a source, each with its own line, by the line of its heading."""
    fenced = _fenced(lines)
    found = {}
    for index, line in enumerate(lines):
        if fenced[index] or not _MEANT.match(line):
            continue
        if not (match := _SETTINGS.match(line)):
            raise ContextError(f"line {index + 1}: write settings on one line, as in <!-- prompt: NAME=VALUE -->")
        below = next((later for later in range(index + 1, len(lines)) if lines[later].strip()), index)
        if fenced[below] or not _HEADING.match(lines[below]):
            raise ContextError(f"line {index + 1}: settings go right above a heading")
        try:
            found[below] = (index, read_settings(match[1], names))
        except ContextError as error:
            raise ContextError(f"line {index + 1}: {error}") from error
    return found


def _tree(
    lines: list[str], fenced: list[bool], start: int, name: str, least: int, settings: dict[int, Settings]
) -> _Section:
    root = _Section(name, 0, start, len(lines))
    stack = [root]
    topics = _topics(lines, fenced, start, least)
    for index in range(start, len(lines)):
        line, before = lines[index], lines[index - 1] if index > start else ""
        title, resumed = "", False
        if not fenced[index] and (match := _HEADING.match(line)):
            level, title = len(match[1]), match[2].rstrip(": ")
        elif not fenced[index] and (match := _LABEL.match(line)):
            if before.strip() and not _LABEL.match(before):
                continue  # bold words in the middle of a paragraph
            level, title = _LABEL_LEVEL, match[2]
        elif index in topics:
            level, title = _ITEM_LEVEL + _indent(line), topics[index]
        elif line.strip() and not before.strip() and not (fenced[index] and fenced[index - 1]):
            level, resumed = _ITEM_LEVEL + _indent(line), True
            if level + stack[-1].resumed > stack[-1].level:
                continue  # it belongs to the item or to the text that we are in
        else:
            continue
        while stack[-1].level >= level:
            stack.pop().end = index
        section = _Section(title or "Untitled", level, index, len(lines), resumed=resumed, settings=settings.get(index))
        stack[-1].children.append(section)
        stack.append(section)
    return root


def _introduces(text: str) -> bool:
    """Whether a paragraph announces what follows, as in "Do these:" or "**Never** do *these:*"."""
    return text.rstrip(" *_").endswith(":")


def _blocks(lines: list[str], fenced: list[bool], start: int, end: int) -> list[tuple[int, int]]:
    """Paragraphs, list items, tables and code fences, each kept whole."""
    starts = [start]
    margin: int | None = None  # the indent of the list we are in
    for index in range(start + 1, end):
        line, before = lines[index], lines[index - 1]
        if fenced[index] and fenced[index - 1] or not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        item = None if fenced[index] else _ITEM.match(line)
        if item and (margin is None or indent <= margin):
            margin = indent
            starts.append(index)
        elif not before.strip() and (margin is None or indent <= margin):
            margin = None
            starts.append(index)
    blocks = list(zip(starts, starts[1:] + [end]))
    # A line that introduces what follows ("Do these:") stays with it, as does a heading.
    joined: list[tuple[int, int]] = []
    leads = False
    for first, last in blocks:
        if leads:
            joined[-1] = (joined[-1][0], last)
        else:
            joined.append((first, last))
        text = "\n".join(lines[first:last]).rstrip()
        named = _HEADING.match(text) or _LABEL.fullmatch(text)
        leads = _introduces(text) or (not fenced[first] and "\n" not in text and bool(named))
    return joined


def _fitting(lines: list[str], fenced: list[bool], start: int, end: int, limit: int) -> list[tuple[int, int]]:
    """The blocks of a stretch. A list item that is too large is divided at the items inside it."""
    result = []
    for first, last in _blocks(lines, fenced, start, end):
        inner = 0
        if _size(lines, first, last) > limit:
            deeper = (
                index
                for index in range(first + 1, last)
                if not fenced[index] and _ITEM.match(lines[index]) and _indent(lines[index]) > _indent(lines[first])
            )
            inner = next(deeper, 0)
        result += [(first, inner), *_fitting(lines, fenced, inner, last, limit)] if inner else [(first, last)]
    return result


def _size(lines: list[str], start: int, end: int) -> int:
    return len("\n".join(lines[start:end]).strip("\n"))


def _leads(lines: list[str], fenced: list[bool], start: int, block: int) -> tuple[str, ...]:
    """The words after `start` that introduce the lists this block is in, from the outermost on.

    "Never do these:" has to go with each item that is divided from it, or the item says the opposite.
    """
    margin, index = _indent(lines[block]), block - 1
    while index >= start and (
        fenced[index]
        or not lines[index].strip()
        or _COMMENT.match(lines[index])
        or _indent(lines[index]) > margin
        or _indent(lines[index]) == margin
        and _ITEM.match(lines[index])
    ):
        index -= 1
    if index < start or _HEADING.match(lines[index]):
        return ()
    first = index
    while first > start and not _ITEM.match(lines[first]) and lines[first - 1].strip():
        if fenced[first - 1] or _HEADING.match(lines[first - 1]):
            break
        first -= 1
    text = " ".join(line.strip() for line in lines[first : index + 1])
    outer = _leads(lines, fenced, start, first) if _ITEM.match(lines[first]) else ()
    text = _ITEM.sub("", text).strip()
    if first == start:
        text = _LABEL.sub("", text).strip()  # the title has it already; elsewhere it can be the "**Never**" of the list
    if not _introduces(text) or not re.search(r"\w", text) or not _ITEM.match(lines[block]):
        return outer
    sentences = re.split(r"(?<=[.!?])\s+", _LINK.sub(r"\1", text).replace("**", "").strip(" *_"))
    while len(sentences) > 1 and len(" ".join(sentences)) > _LEAD:
        sentences.pop(0)
    return (*outer, " ".join(sentences))


def _pieces(
    lines: list[str],
    fenced: list[bool],
    section: _Section,
    path: tuple[str, ...],
    limit: int,
    outer: Settings,
    begun: int | None = None,
) -> list[tuple[tuple[str, ...], int, int, Settings]]:
    """The parts of a section, each with its titles. `begun` is where the text began that this one goes on with."""
    begun = section.start if begun is None else begun
    settings = section.settings.over(outer) if section.settings else outer
    # A heading alone is no piece: its words are in the titles below it. A label's line has text.
    own = section.start + (0 < section.level < _LABEL_LEVEL)
    has_text = not section.children or any(line.strip() for line in lines[own : section.own_end])
    under_one_title = section.level == 0 and len(section.children) == 1 and not has_text
    if _size(lines, section.start, section.end) <= limit and not under_one_title and not section.divided:
        under: list[tuple[str, ...]] = [()]
        if section.resumed:
            blocks = _blocks(lines, fenced, section.start, section.end)
            under = [_leads(lines, fenced, begun, start) for start, _ in blocks]
        if all(leads[: len(under[0])] == under[0] for leads in under):
            return [((*path, *under[0]), section.start, section.end, settings)]
    result = []
    if has_text:
        packed: list[tuple[tuple[str, ...], int, int]] = []
        for start, end in _fitting(lines, fenced, section.start, section.own_end, limit):
            leads = _leads(lines, fenced, begun, start)
            above, first, _ = packed[-1] if packed else ((), start, end)
            # What a list's words do not introduce is not put under them.
            if packed and _size(lines, first, end) <= limit and leads[: len(above)] == above:
                packed[-1] = (above, first, end)
            else:
                packed.append((leads, start, end))
        result += [((*path, *leads), start, end, settings) for leads, start, end in packed]
    for child in section.children:
        leads = _leads(lines, fenced, begun, child.start) if child.level >= _ITEM_LEVEL else ()
        below = path if child.resumed else (*path, *leads, child.title)
        result += _pieces(lines, fenced, child, below, limit, settings, begun if child.resumed else None)
    return result


def _slug(title: str) -> str:
    return re.sub(r"[\W_]+", "-", title.lower()).strip("-")[:60].strip("-") or "section"


def split_text(text: str, name: str, source: str, limit: int = SIZE, contexts: Iterable[str] = ()) -> list[Prompt]:
    """The prompts of one file. `name` starts each id; `source` is recorded in each prompt.

    `contexts` are the names that a comment such as `<!-- prompt: stage=2.3 -->` may use.
    """
    lines = text.splitlines()
    settings = section_settings(lines, contexts)
    for comment, _ in settings.values():
        lines[comment] = ""  # for this tool, and not for the agent
    fenced = _fenced(lines)
    marked = {heading: each for heading, (_, each) in settings.items()}
    root = _tree(lines, fenced, front_matter(lines), name, limit // _TOPIC, marked)
    used: set[str] = set()
    prompts = []
    for path, start, end, given in _pieces(lines, fenced, root, (name,), limit, Settings()):
        while start < end and not lines[start].strip():
            start += 1
        while end > start and not lines[end - 1].strip():
            end -= 1
        if start == end:
            continue
        slug = unique = _slug(topic(path))
        count = 1
        while unique in used:
            count += 1
            unique = f"{slug}-{count}"
        used.add(unique)
        prompts.append(
            Prompt(
                id=f"{name}/{unique}",
                title=SEPARATOR.join(path[1:] or path),
                source=source,
                lines=(start + 1, end),
                body="\n".join(lines[start:end]),
                **vars(given),
                from_source=bool(settings),
                max=0 if limit == SIZE else limit,
            )
        )
    return prompts


@dataclass
class Changes:
    """What a split does to the library's folder for one source."""

    prompts: list[Prompt]
    write: list[Prompt]  # new, or different from what is on disk
    remove: list[Prompt]  # on disk, and no longer in the source
    edited: list[Prompt]  # edited by hand, and about to be replaced or removed
    dropped: list[
        tuple[Prompt, Prompt | None]
    ]  # had settings made by hand that are not kept; and what has its text now


def _set_by_hand(prompt: Prompt) -> dict[str, Any]:
    if prompt.from_source:
        return {}
    return {name: getattr(prompt, name) for name in vars(Settings()) if getattr(prompt, name)}


def plan(prompts: list[Prompt], folder: Path, always: str | None = None) -> Changes:
    """Compare a fresh split with the folder. Settings made by hand there are kept, unless the source has its own."""
    if always and any(prompt.from_source for prompt in prompts):
        raise LibraryError("--always has no place here: this source has settings, so write always above the headings")
    paths = {prompt.id: folder / (prompt.id.split("/", 1)[1] + ".md") for prompt in prompts}
    old: dict[str, tuple[Prompt, bool]] = {}
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        if is_prompt(path):
            prompt, edited = load_file(path)
            old[prompt.id] = (prompt, edited)
        elif path in paths.values():
            raise LibraryError(f"{path} is in the way: it is not a prompt that split wrote")

    # Settings go with the same text under the same id, then with the same text wherever its
    # id moved to, and only then with the id, where that text was changed and not moved.
    texts = {prompt.body for prompt in prompts}
    unclaimed = {prompt.id: prompt for prompt, _ in old.values() if _set_by_hand(prompt)}
    settings: dict[str, Prompt] = {}
    for same in (
        lambda new, before: new.id == before.id and new.body == before.body,
        lambda new, before: new.body == before.body,
        lambda new, before: new.id == before.id and before.body not in texts,
    ):
        for prompt in prompts:
            if prompt.id not in settings and not prompt.from_source:
                before = next((before for before in unclaimed.values() if same(prompt, before)), None)
                if before:
                    settings[prompt.id] = unclaimed.pop(before.id)

    pattern = re.compile(always, re.IGNORECASE) if always else None
    by_hand = [*unclaimed.values(), *(prompt for prompt, _ in old.values() if prompt.overruled)]
    bodies = {prompt.body for prompt, _ in old.values()}
    result = Changes([], [], [], [], [])
    for prompt in prompts:
        before, edited = old.pop(prompt.id, (None, False))
        if kept := settings.get(prompt.id):
            prompt = replace(prompt, **_set_by_hand(kept))
        marked = prompt.always or bool(pattern and pattern.search(prompt.title))
        prompt = replace(prompt, path=str(paths[prompt.id]), always=marked)
        result.prompts.append(prompt)
        if before != prompt or edited:
            result.write.append(prompt)
        if before and edited and before.body not in texts:
            result.edited.append(before)
    for lost in by_hand:
        with_text = [prompt for prompt in result.prompts if prompt.body == lost.body]
        with_text.sort(key=lambda prompt: prompt.id != lost.id)
        with_text += [prompt for prompt in result.prompts if prompt.id == lost.id and prompt.body not in bodies]
        successor = with_text[0] if with_text else None
        if not successor or any(getattr(successor, name) != getattr(lost, name) for name in vars(Settings())):
            result.dropped.append((lost, successor))
    for before, edited in old.values():
        result.remove.append(before)
        if edited and before.body not in texts:
            result.edited.append(before)
    return result


def apply(changes: Changes) -> None:
    for prompt in changes.remove:
        Path(prompt.path).unlink()
    for prompt in changes.write:
        path = Path(prompt.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dump(prompt), encoding="utf-8")
