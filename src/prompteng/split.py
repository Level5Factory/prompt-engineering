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
_COMMENT = re.compile(r"^\s*<!--.*-->\s*$", re.DOTALL)  # matched line by line, so DOTALL is only for CodeQL
_OPENING = re.compile(r"^\s*<!--(?!.*-->)")  # of a comment that goes on
_FORBIDS = re.compile(  # also as in "__Never__", where a mark for bold stands beside the word
    r"(?<![^\W_])(?:never|no|nobody|none|not|nothing|cannot|avoid|without|banned|forbidden|prohibited)(?![^\W_])"
    r"|n['\u2019]t(?![^\W_])",
    re.IGNORECASE,
)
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


def to_lines(text: str) -> list[str]:
    """The lines of a file as an editor counts them. `splitlines` also ends one at a form feed, among others."""
    return re.split(r"\r\n?|\n", re.sub(r"(?:\r\n?|\n)\Z", "", text)) if text else []


def _fenced(lines: list[str]) -> list[str]:
    """For each line the end of the code fence or of the comment of several lines that it belongs to, if any."""
    inside, marker, result = False, "", []
    last = max((index for index, line in enumerate(lines) if "-->" in line), default=0)
    for index, line in enumerate(lines):
        match = _FENCE.match(line)
        if not inside and match:
            inside, marker = True, match[1]
            result.append(marker)
        elif not inside and index < last and _OPENING.match(line) and not _MEANT.match(line):
            inside, marker = True, "-->"
            result.append(marker)
        elif inside:
            result.append(marker)
            closing = line.strip()
            if marker == "-->":
                inside = marker not in line
            elif len(closing) >= len(marker) and set(closing) == {marker[0]}:
                inside = False
        else:
            result.append("")
    return result


def _depths(lines: list[str], fenced: list[str]) -> list[int]:
    """For each line where a paragraph or a list item begins, how deep that is indented.

    The first line tells, as a paragraph in an item may go on without an indent. Up to three spaces more than the text
    of that item has, or than none outside of items, mean nothing. Four make it code.
    """
    depths = [_indent(line) for line in lines]
    items: list[tuple[int, int]] = []  # how deep those are that we are in, and where the text of each begins
    begun = None  # where the paragraph that we are in begins, if it is in no item
    for index, line in enumerate(lines):
        item = _ITEM.match(line)
        if fenced[index] or not line.strip() or _COMMENT.match(line):
            begun = None
        elif _HEADING.match(line):
            begun, items = None, []
        elif item or index == 0 or not lines[index - 1].strip() or _apart(lines, fenced, index - 1):
            while items and items[-1][0] >= depths[index]:
                items.pop()
            begun = None if item or items else index
            depth, text = items[-1] if items else (-2, 0)
            if item:
                items.append((depths[index], item.end()))
            elif depths[index] < text + 4:
                # A list in the item counts as below it from two spaces on, whatever the width of "10. ".
                depths[index] = min(depths[index], depth + 2)
        elif begun is not None and depths[index] < 4:
            depths[begun] = 0
    return depths


def _apart(lines: list[str], fenced: list[str], index: int) -> bool:
    """Whether a line ends the paragraph above it and is no part of one."""
    return bool(fenced[index] or _HEADING.match(lines[index]) or _COMMENT.match(lines[index]))


def _remark(lines: list[str], fenced: list[str], index: int) -> bool:
    """Whether a line is a comment or a part of one, which is no text of the file."""
    return fenced[index] == "-->" or not fenced[index] and bool(_COMMENT.match(lines[index]))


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


def _topics(lines: list[str], fenced: list[str], start: int, least: int) -> dict[int, str]:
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
        if fenced[index] not in ("", "-->") or not _MEANT.match(line):
            continue
        if fenced[index]:
            raise ContextError(f"line {index + 1}: these settings are in a comment that begins above; close that one")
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
    lines: list[str], fenced: list[str], start: int, name: str, least: int, settings: dict[int, Settings]
) -> _Section:
    root = _Section(name, 0, start, len(lines))
    stack = [root]
    topics = _topics(lines, fenced, start, least)
    for index in range(start, len(lines)):
        line, before = lines[index], lines[index - 1] if index > start else ""
        title, resumed, item = "", False, not fenced[index] and _ITEM.match(line)
        if not fenced[index] and (match := _HEADING.match(line)):
            level, title = len(match[1]), match[2].rstrip(": ")
        elif not fenced[index] and (match := _LABEL.match(line)):
            if before.strip() and not _LABEL.match(before):
                continue  # bold words in the middle of a paragraph
            level, title = _LABEL_LEVEL, match[2]
        elif index in topics:
            level, title = _ITEM_LEVEL + _indent(line), topics[index]
        elif line.strip() and (item or not before.strip()) and not (fenced[index] and fenced[index - 1]):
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


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", text)


def _paragraph(lines: list[str], fenced: list[str], start: int, index: int) -> tuple[int, str]:
    """Where the paragraph or the list item that holds a line begins, and its text up to the first item inside it."""
    first = last = index
    while first > start and not _ITEM.match(lines[first]) and lines[first - 1].strip():
        if _apart(lines, fenced, first - 1):
            break
        first -= 1
    while last + 1 < len(lines) and lines[last + 1].strip():
        if _ITEM.match(lines[last + 1]) or _apart(lines, fenced, last + 1):
            break
        last += 1
    return first, " ".join(line.strip() for line in lines[first : last + 1])


def _sentence(text: str) -> str:
    """An introduction as a part of a title: its last sentences, without marks."""
    sentences = _sentences(_LINK.sub(r"\1", text).replace("**", "").strip(" *_"))
    while len(sentences) > 1 and len(" ".join(sentences)) > _LEAD:
        sentences.pop(0)
    return " ".join(sentences)


def _blocks(lines: list[str], fenced: list[str], start: int, end: int) -> list[tuple[int, int]]:
    """Paragraphs, list items, tables and code fences, each kept whole."""
    starts = [start]
    margin: int | None = None  # the indent of the list we are in
    for index in range(start + 1, end):
        line, before = lines[index], lines[index - 1]
        if fenced[index] and fenced[index - 1] == fenced[index] or not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        item = None if fenced[index] else _ITEM.match(line)
        if item and (margin is None or indent <= margin):
            margin = indent
            starts.append(index)
        elif (not before.strip() or fenced[index - 1] not in ("", "-->")) and (margin is None or indent <= margin):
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
        held = [index for index in range(first, last) if lines[index].strip() and not _remark(lines, fenced, index)]
        if not held:
            continue  # a comment does not come between the two
        text = _paragraph(lines, fenced, first, held[-1])[1]
        named = len(held) == 1 and bool(_HEADING.match(text) or _LABEL.fullmatch(text))
        leads = not fenced[held[-1]] and (named or _introduces(text))
    return joined


def _fitting(lines: list[str], fenced: list[str], start: int, end: int, limit: int) -> list[tuple[int, int]]:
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


def _leads(
    lines: list[str], fenced: list[str], depths: list[int], begun: _Section, block: int, since: int | None = None
) -> tuple[str, ...]:
    """The words in a section, or `since` a line of it, that introduce what this block is in, from the outermost on.

    "Never do these:" has to go with each item that is divided from it, or the item says the opposite.
    """
    start = begun.start if since is None else since
    found: list[str] = []  # from the innermost on
    depth = 0  # of the last paragraph or item that we came to
    beside = False  # whether the block is only a paragraph in the same item as the one that we look for the words of
    while True:
        while block + 1 < len(lines) and (not lines[block].strip() or _remark(lines, fenced, block)):
            block += 1  # a comment goes with what follows it
        margin, index = _indent(lines[block]), block - 1
        item, code = _ITEM.match(lines[block]), fenced[block]
        group = not item and not code and _introduces(_paragraph(lines, fenced, start, block)[1])  # as "In production:"
        near = bool(code) or group
        if beside:
            margin, item, code, near = depth, None, "", False  # what introduces it is not for the other
        while index >= start:
            begins, other = index, None if fenced[index] else _ITEM.match(lines[index])
            aside = not other and (fenced[index] or not lines[index].strip() or _COMMENT.match(lines[index]))
            if not aside:
                if not other:
                    if _HEADING.match(lines[index]):
                        break
                    begins, text = _paragraph(lines, fenced, start, index)
                    other = _ITEM.match(lines[begins])
                free = depth <= margin + 1  # nothing deeper stands below it, which its words would be for
                depth, later = depths[begins], lines[begins + 1 : index + 1]
                # The next list's words can stand right under the last item of this one, and are its text then.
                right_under = free and any(_indent(line) <= margin for line in later)
                if (item or near) and right_under and _introduces(text):
                    break
                if depth < margin or depth == margin and not (other or beside):
                    break
            # Words introduce a list also behind code, and code only behind other code.
            near = near and bool(aside and (code or fenced[index] in ("", "-->")))
            index = begins - 1
        if index < start or _HEADING.match(lines[index]):
            break
        first, text = _paragraph(lines, fenced, start, index)
        inside = _ITEM.match(lines[first])
        text = _ITEM.sub("", text).strip()
        if first == begun.start and begun.level:
            text = _LABEL.sub("", text).strip()  # the title has it; elsewhere it can be the "**Never**" of the list
        told = (item or near) and _introduces(text) and re.search(r"\w", text)
        # Of the words above a group only those that forbid something count.
        if told and (item or code or _FORBIDS.search(text)):
            found.append(_sentence(text))
        beside = not told and not inside
        if beside and not depth:
            break  # no item is around them
        block = first
    return tuple(reversed(found))


def _pieces(
    lines: list[str],
    fenced: list[str],
    depths: list[int],
    section: _Section,
    path: tuple[str, ...],
    limit: int,
    outer: Settings,
    begun: _Section | None = None,
) -> list[tuple[tuple[str, ...], int, int, Settings]]:
    """The parts of a section, each with its titles. `begun` is the section whose text this one goes on with."""
    begun = begun or section
    settings = section.settings.over(outer) if section.settings else outer
    # A heading alone is no piece: its words are in the titles below it. A label's line has text.
    own = section.start + (0 < section.level < _LABEL_LEVEL)
    has_text = not section.children or any(line.strip() for line in lines[own : section.own_end])
    under_one_title = section.level == 0 and len(section.children) == 1 and not has_text

    def complete(above: tuple[str, ...], first: int, block: int) -> bool:
        """Whether a block has just the words that introduce it, in a piece from `first` on that has those `above`."""
        words = _leads(lines, fenced, depths, begun, block, first)
        return _leads(lines, fenced, depths, begun, block) == (*above, *words)

    if _size(lines, section.start, section.end) <= limit and not (under_one_title or section.divided):
        under = _leads(lines, fenced, depths, begun, section.start) if section.resumed else ()
        blocks = _blocks(lines, fenced, section.start, section.end) if section.resumed else []
        if all(complete(under, section.start, block) for block, _ in blocks):
            return [((*path, *under), section.start, section.end, settings)]
    result = []
    if has_text:
        packed: list[tuple[tuple[str, ...], int, int]] = []
        for start, end in _fitting(lines, fenced, section.start, section.own_end, limit):
            above, first, _ = packed[-1] if packed else ((), start, end)
            # What a list's words do not introduce is not put under them.
            if packed and _size(lines, first, end) <= limit and complete(above, first, start):
                packed[-1] = (above, first, end)
            else:
                packed.append((_leads(lines, fenced, depths, begun, start), start, end))
        result += [((*path, *leads), start, end, settings) for leads, start, end in packed]
    for child in section.children:
        leads = _leads(lines, fenced, depths, begun, child.start) if child.level >= _ITEM_LEVEL else ()
        below = path if child.resumed else (*path, *leads, child.title)
        result += _pieces(lines, fenced, depths, child, below, limit, settings, begun if child.resumed else None)
    return result


def _slug(title: str) -> str:
    return re.sub(r"[\W_]+", "-", title.lower()).strip("-")[:60].strip("-") or "section"


def split_text(text: str, name: str, source: str, limit: int = SIZE, contexts: Iterable[str] = ()) -> list[Prompt]:
    """The prompts of one file. `name` starts each id; `source` is recorded in each prompt.

    `contexts` are the names that a comment such as `<!-- prompt: stage=2.3 -->` may use.
    """
    lines = to_lines(text)
    settings = section_settings(lines, contexts)
    for comment, _ in settings.values():
        lines[comment] = ""  # for this tool, and not for the agent
    fenced = _fenced(lines)
    marked = {heading: each for heading, (_, each) in settings.items()}
    root = _tree(lines, fenced, front_matter(lines), name, limit // _TOPIC, marked)
    used: set[str] = set()
    prompts = []
    for path, start, end, given in _pieces(lines, fenced, _depths(lines, fenced), root, (name,), limit, Settings()):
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
    stray: list[Prompt]  # in another folder, and by its name from this source, which has no such section


def _set_by_hand(prompt: Prompt) -> dict[str, Any]:
    if prompt.from_source:
        return {}
    return {name: getattr(prompt, name) for name in vars(Settings()) if getattr(prompt, name)}


def plan(prompts: list[Prompt], folder: Path, always: str | None = None) -> Changes:
    """Compare a fresh split with the folder. Settings made by hand there are kept, unless the source has its own."""
    if always and any(prompt.from_source for prompt in prompts):
        raise LibraryError("--always has no place here: this source has settings, so write always above the headings")
    paths = {prompt.id: folder / (prompt.id.split("/", 1)[1] + ".md") for prompt in prompts}
    sources = {prompt.source for prompt in prompts}
    texts = {prompt.body for prompt in prompts}
    old: dict[str, tuple[Prompt, bool]] = {}
    stray: list[Prompt] = []
    for path in sorted(folder.parent.rglob("*.md")):  # somebody may have put one elsewhere
        if not is_prompt(path):
            if path in paths.values():
                raise LibraryError(f"{path} is in the way: it is not a prompt that split wrote")
            continue
        try:
            prompt, edited = load_file(path)
        except LibraryError:
            if path.parent == folder:
                raise
            continue  # it may be of another source, and that one says so
        if path.parent != folder:
            ours = prompt.source in sources  # else it is of another split, as in a repository that is shared here
            if prompt.id not in paths:
                if ours and prompt.id.split("/", 1)[0] == folder.name:
                    stray.append(prompt)
                continue
            if not ours or prompt.body not in texts:  # its source can also have the same name in a shared repository
                back = f"move it back to {paths[prompt.id]}"
                raise LibraryError(
                    f"{path} is {prompt.id} as well, with a text that {prompt.source} does not have. If you moved it, "
                    f"{back}. If it is not from that file, pass --name to keep yours apart"
                    if ours
                    else f"{path} is {prompt.id} as well, from {prompt.source}. Pass --name to keep yours apart. "
                    f"If your file was called {prompt.source} before, {back}"
                )
        elif prompt.id.split("/", 1)[0] != folder.name and prompt.source not in sources:
            if path in paths.values():
                raise LibraryError(f"{path} is in the way: it is {prompt.id}. Split {prompt.source} first")
            continue  # the split of its own source moves it back
        if prompt.id in old:
            raise LibraryError(f"{path}: the id {prompt.id} is already used by {old[prompt.id][0].path}; delete one of them")
        old[prompt.id] = (prompt, edited)

    # Settings go with the same text under the same id, then with the same text wherever its
    # id moved to, and only then with the id, where that text was changed and not moved.
    moved = [prompt for prompt, _ in old.values() if prompt.id in paths and prompt.path != str(paths[prompt.id])]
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
    result = Changes([], [], moved, [], [], stray)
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
