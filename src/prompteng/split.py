"""Break one large instruction file into small prompts, losing no line of it.

The text is never reworded. A heading's section stays whole while it fits, and
is otherwise divided at its subheadings, then at paragraphs that open with a
bold label, then between paragraphs and list items.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from .library import LibraryError, Prompt, dump, is_prompt, load_file

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_LABEL = re.compile(r"^(\*\*|__)(?=\S)(.+?)[.:]?\1")  # a paragraph's opening "**Name.**"
_LABEL_LEVEL = 7  # below every real heading
_FENCE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?(`{3,}(?!.*`)|~{3,})")
_KEY = re.compile(r"""^["']?[\w.-]+["']?\s*:(\s|$)""")
_SETTING = re.compile(r"""^["']?(name|description|title|globs|paths|applyTo|alwaysApply)["']?\s*:(\s|$)""")
_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+")


@dataclass
class _Section:
    title: str
    level: int
    start: int  # indexes into the list of lines, end excluded
    end: int = 0
    children: list[_Section] = field(default_factory=list)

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


def _tree(lines: list[str], fenced: list[bool], start: int, name: str) -> _Section:
    root = _Section(name, 0, start, len(lines))
    stack = [root]
    for index in range(start, len(lines)):
        if fenced[index]:
            continue
        if match := _HEADING.match(lines[index]):
            level = len(match[1])
        elif match := _LABEL.match(lines[index]):
            before = lines[index - 1] if index > start else ""
            if before.strip() and not _LABEL.match(before):
                continue  # bold words in the middle of a paragraph
            level = _LABEL_LEVEL
        else:
            continue
        while stack[-1].level >= level:
            stack.pop().end = index
        section = _Section(match[2] or "Untitled", level, index, len(lines))
        stack[-1].children.append(section)
        stack.append(section)
    return root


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
        leads = text.endswith(":") or (not fenced[first] and "\n" not in text and bool(named))
    return joined


def _size(lines: list[str], start: int, end: int) -> int:
    return len("\n".join(lines[start:end]).strip("\n"))


def _pieces(
    lines: list[str], fenced: list[bool], section: _Section, path: tuple[str, ...], limit: int
) -> list[tuple[tuple[str, ...], int, int]]:
    if _size(lines, section.start, section.end) <= limit:
        return [(path, section.start, section.end)]
    result = []
    # A heading alone is no piece: its words are in the titles below it. A label's line has text.
    own = section.start + (0 < section.level < _LABEL_LEVEL)
    if not section.children or any(line.strip() for line in lines[own : section.own_end]):
        packed: list[tuple[int, int]] = []
        for start, end in _blocks(lines, fenced, section.start, section.own_end):
            if packed and _size(lines, packed[-1][0], end) <= limit:
                packed[-1] = (packed[-1][0], end)
            else:
                packed.append((start, end))
        result += [(path, start, end) for start, end in packed]
    for child in section.children:
        result += _pieces(lines, fenced, child, (*path, child.title), limit)
    return result


def _slug(title: str) -> str:
    return re.sub(r"[\W_]+", "-", title.lower()).strip("-")[:60].strip("-") or "section"


def split_text(text: str, name: str, source: str, limit: int = 2000) -> list[Prompt]:
    """The prompts of one file. `name` starts each id; `source` is recorded in each prompt."""
    lines = text.splitlines()
    fenced = _fenced(lines)
    root = _tree(lines, fenced, front_matter(lines), name)
    used: set[str] = set()
    prompts = []
    pieces = _pieces(lines, fenced, root, (name,), limit)
    for path, start, end in pieces:
        while start < end and not lines[start].strip():
            start += 1
        while end > start and not lines[end - 1].strip():
            end -= 1
        if start == end:
            continue
        slug = unique = _slug(path[-1])
        count = 1
        while unique in used:
            count += 1
            unique = f"{slug}-{count}"
        used.add(unique)
        prompts.append(
            Prompt(
                id=f"{name}/{unique}",
                title=" > ".join(path[1:] or path),
                source=source,
                lines=(start + 1, end),
                body="\n".join(lines[start:end]),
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
    dropped: list[Prompt]  # had `when` or `always` set, and have no successor to take them


def plan(prompts: list[Prompt], folder: Path, always: str | None = None) -> Changes:
    """Compare a fresh split with the folder. `when` and `always` set by hand are kept."""
    paths = {prompt.id: folder / (prompt.id.split("/", 1)[1] + ".md") for prompt in prompts}
    old: dict[str, tuple[Prompt, bool]] = {}
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        if is_prompt(path):
            prompt, edited = load_file(path)
            old[prompt.id] = (prompt, edited)
        elif path in paths.values():
            raise LibraryError(f"{path} is in the way: it is not a prompt that split wrote")
    source = prompts[0].source if prompts else None
    for prompt, _ in old.values():
        if source is not None and prompt.source != source:
            raise LibraryError(f"{folder} already holds {prompt.source}; pass --name to keep {source} apart")

    # Settings go with the same text under the same id, then with the same text wherever its
    # id moved to, and only then with the id, where that text was changed and not moved.
    texts = {prompt.body for prompt in prompts}
    unclaimed = {prompt.id: prompt for prompt, _ in old.values() if prompt.when or prompt.always}
    settings: dict[str, Prompt] = {}
    for same in (
        lambda new, before: new.id == before.id and new.body == before.body,
        lambda new, before: new.body == before.body,
        lambda new, before: new.id == before.id and before.body not in texts,
    ):
        for prompt in prompts:
            if prompt.id not in settings:
                before = next((before for before in unclaimed.values() if same(prompt, before)), None)
                if before:
                    settings[prompt.id] = unclaimed.pop(before.id)

    pattern = re.compile(always, re.IGNORECASE) if always else None
    result = Changes([], [], [], [], list(unclaimed.values()))
    for prompt in prompts:
        before, edited = old.pop(prompt.id, (None, False))
        kept = settings.get(prompt.id)
        prompt = replace(
            prompt,
            path=str(paths[prompt.id]),
            when=kept.when if kept else (),
            always=bool(kept and kept.always or pattern and pattern.search(prompt.title)),
        )
        result.prompts.append(prompt)
        if before != prompt or edited:
            result.write.append(prompt)
        if before and edited and before.body not in texts:
            result.edited.append(before)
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
