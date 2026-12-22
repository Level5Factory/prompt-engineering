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
_OPENING = re.compile(r"^\s*<!--(?!.*-->)")  # of a comment that goes on
_FORBIDS = re.compile(  # also as in "__Never__", where a mark for bold stands beside the word
    r"(?<![^\W_])(?:never|not|no|cannot|avoid|without|forbidden)(?![^\W_])|n['\u2019]t(?![^\W_])", re.IGNORECASE
)
_FORCE = frozenset("always avoid cannot do don ever may must mustn never no not only please shall should t".split())
_POINTS = re.compile(r"(?<![^\W_])(?:this|these|those|following|below)(?![^\W_])", re.IGNORECASE)
_POINTING = re.compile(  # an order that ends so, as "Do not do any of these." or "Never edit these files"
    rf"\W*(?:(?:{'|'.join(sorted(_FORCE))}|you)\W+)+(?:.*\W)?{_POINTS.pattern}(?:\W*|\s+\w+[*_]*)$", re.IGNORECASE
)
_WHERE = re.compile(  # how a group begins that says where or when, as "On a server:"
    r"(?:after|as|at|before|by|during|for|from|if|in|inside|on|once|outside|under|unless|until|when|where|while|with)"
    r"(?:ever|in|out)?(?![^\W_])",
    re.IGNORECASE,
)
_ORDERS = re.compile(  # what a group has that says itself how to take what follows, as "Always do these:"
    r"(?<![^\W_])(?:allowed|always|cannot|do|don['\u2019]t|good|instead|must|never|ok|okay|please|required|shall|should|yes)"
    r"(?![^\W_])",
    re.IGNORECASE,
)
_VERB = (
    r"(?<![^\W_])(?:add|apply|ask|call|check|choose|do|ensure|execute|follow|install|invoke|keep|make|prefer|read|run|take"
    r"|try|type|use|write)(?![^\W_])"
)
_ACTS = re.compile(  # how an order begins that has no such word, as "Run:" or "Then use the first one:"
    rf"(?:(?:finally|first|next|now|then)\W+)?{_VERB}"
    rf"(?:\W*$|\W+(?:an?|all|each|every|only|the|your)(?![^\W_])|\W.*{_POINTS.pattern})",
    re.IGNORECASE,
)
_ENDS_IN_ACT = re.compile(  # as "Before a release run these:"
    rf"{_VERB}(?:\W+(?:the\W+)?{_POINTS.pattern}(?:\s+\w+)?)?\W*$", re.IGNORECASE
)
_BESIDES = re.compile(  # as in "And this:" or "Or these files:"
    rf"\W*(?:also|and|nor|or)\W+(?:the\W+)?{_POINTS.pattern}(?:\s+\w+)?\W*$", re.IGNORECASE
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
    freed: bool = False  # an order such as "Always do these:", so that no "Never do these:" above is for it
    settings: Settings | None = None
    known: dict[tuple[int, int], tuple[str, ...]] = field(default_factory=dict)  # by _leads, from a line on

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
    lines: list[str], fenced: list[str], start: int, name: str, least: int, settings: dict[int, Settings]
) -> _Section:
    root = _Section(name, 0, start, len(lines))
    stack = [root]
    topics = _topics(lines, fenced, start, least)

    def open_section(title: str, level: int, index: int, resumed: bool = False, freed: bool = False) -> None:
        while stack[-1].level >= level:
            stack.pop().end = index
        section = _Section(title or "Untitled", level, index, len(lines), [], resumed, freed, settings.get(index))
        stack[-1].children.append(section)
        stack.append(section)

    # "**Never** do these:" is no name for the text after its list. Where that is unclear, its words are kept.
    ends = False  # whether the last label is no name, so that text can end it
    past = False  # whether plain text does so now, as a list or code has come since
    whole = False  # whether its sentence says it all, so that "To release:" ends it too
    led: tuple[str, ...] = ()  # what introduces this block, as "Never do these:" and then "In production:"
    alone = False  # whether the label has no text, so that only an order such as "Always do these:" ends it
    group = ""  # the last paragraph that introduced something, as "In production:"
    under = 0  # the level of the headings or labels that words such as "Never do these:" introduce
    free = False  # whether an order such as "Always do these:" has come since the last of these headings
    line = ""
    for index in range(start, len(lines)):
        if _remark(lines, fenced, index):
            continue  # what is around a comment belongs together as if it were not there
        before, line = line, lines[index]
        if not line.strip() or fenced[index] and index > start and fenced[index - 1] == fenced[index]:
            line = ""  # what is right under code is a paragraph of its own
            continue
        item = not fenced[index] and bool(_ITEM.match(line))
        if not fenced[index] and (match := _HEADING.match(line)):
            level = len(match[1])
            open_section(match[2].rstrip(": "), level, index)
            if _FORBIDS.search(" ".join(led)):
                under = level
            elif level < under or not all(map(_goes_on, led)):
                under = 0
            ends, free, led, group, line = False, False, (), "", ""
            continue
        if not fenced[index] and (match := _LABEL.match(line)):
            if not before.strip() or _LABEL.match(before):  # else they are bold words in the middle of a paragraph
                text = _paragraph(lines, fenced, start, index)[1]
                freed = bool(under and not free and _names_nothing(match[2]) and _orders(text) and not _forbids(text))
                open_section(match[2], _LABEL_LEVEL, index, freed=freed)
                if freed:
                    free = True
                elif _FORBIDS.search(" ".join(led)):
                    under, free = under or _LABEL_LEVEL, False
                elif not all(map(_goes_on, led)):
                    free = True
                led, group = (text,) if _introduces(text) else (), ""
                alone = _names_nothing(text)  # as "**Never**", which is like a heading
                ends = alone or _names_nothing(match[2])
                says_all = not alone and re.search(r"[.!?]\W*$", text) and not _POINTS.search(text)
                past = whole = bool(says_all)  # as in "**Never** drop it."
            continue
        if item or fenced[index]:
            past, whole, led = True, False, ()  # the one right after the label is most likely what it is about
        if not item and before.strip():
            continue
        if not item and not fenced[index] and not _indent(line):
            text = _paragraph(lines, fenced, start, index)[1]
            leads = _introduces(text)
            order = leads and not led and not _forbids(text) and _orders(text)
            acts = _acts(text) and not _acts(group)  # else both are what the label forbids, as "Run this:", "Use this:"
            over = past and not led and not alone and (whole or not leads or acts)
            freed = bool(order and under and not free)
            if freed or ends and (order or over):
                open_section("", _LABEL_LEVEL, index, resumed=True, freed=freed)
                ends, free = False, free or freed
            led, group = (*led, text) if leads else (), text if leads else group
        level = _ITEM_LEVEL + _indent(line)
        if index in topics:
            open_section(topics[index], level, index)
        elif level + stack[-1].resumed <= stack[-1].level:  # else it belongs to the item or to the text that we are in
            open_section("", level, index, resumed=True)
    return root


def _ends_in_colon(text: str) -> bool:
    return text.rstrip(" *_").endswith(":")


def _names_nothing(text: str) -> bool:
    """Whether words only say how to take what follows, as "Never" or a label alone like "**Never do these:**"."""
    words = re.findall(r"[^\W_]+", text.lower())
    label = _LABEL.match(text)
    if not label or text[label.end() :].strip(" :"):
        return bool(words) and _FORCE.issuperset(words)
    points = _ends_in_colon(text) and _POINTS.search(label[2]) or _forbids_these(label[2])
    return _FORCE.issuperset(words) or bool(points)


def _forbids_these(text: str) -> bool:
    """Whether a sentence only forbids what comes next. "If you don't know it, do not use this option!" does not."""
    return len(text) <= _LEAD and bool(_FORBIDS.search(text) and _POINTING.match(text))


def _introduces(text: str) -> bool:
    """Whether a paragraph announces what follows, as in "Do these:", "**Never** do *these:*" or just "**Never**"."""
    if _ends_in_colon(text) or _names_nothing(text):
        return True
    return _forbids_these(_sentences(text)[-1])


def _goes_on(text: str) -> bool:
    """Whether what introduces a group clearly leaves it under the words of the one before, as "On a server:" does."""
    clause = _last_clause(text)
    place = re.match(rf"{_WHERE.pattern}\W+\w+", clause, re.IGNORECASE)  # with the "use" of "In use:"
    acts = place and _ENDS_IN_ACT.search(clause, place.end())
    return bool(_BESIDES.match(text) or place and not acts and not _orders(text))


def _orders(text: str) -> bool:
    """Whether words clearly are an order of their own, as "Always do these:" or "Before a release, run:"."""
    clause = _last_clause(text)
    if _WHERE.match(clause):  # as "On a server that is always on:", but "On a server always do these:" is an order
        end = clause[-_LEAD:]
        return bool(re.search(rf"(?<![^\W_])(?:always|never|please)\W.*{_POINTS.pattern}\W*$", end, re.IGNORECASE))
    return bool(_ORDERS.search(clause)) or _acts(text) and bool(_WHERE.match(_sentences(text)[-1].lstrip(" *_")))


def _acts(text: str) -> bool:
    """Whether words are an order, or else name something to do, as "Run this:"."""
    return bool(_ACTS.match(_last_clause(text)))


def _forbids(text: str) -> bool:
    """Whether such an order is one against something, as "You must not do these:"."""
    return bool(_FORBIDS.search(" ".join(_last_clause(text).split()[:3])))


def _last_clause(text: str) -> str:
    """The part of an introduction that says what to do, as "do these:" in "On a server, do these:"."""
    last = re.sub(r"(?i)^\W*(?:(?:also|and|nor|or)\W+)?", "", _sentences(text)[-1])
    return last if _ORDERS.match(last) else last.split(",")[-1].strip(" *_")  # the first is as in "Instead, run these:"


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", text)


def _paragraph(lines: list[str], fenced: list[str], start: int, index: int) -> tuple[int, str]:
    """Where the paragraph or the list item that holds a line begins, and its text up to the first item inside it."""
    first = last = index
    while first > start and not _ITEM.match(lines[first]) and lines[first - 1].strip():
        if fenced[first - 1] or _HEADING.match(lines[first - 1]) or _COMMENT.match(lines[first - 1]):
            break
        first -= 1
    while last + 1 < len(lines) and lines[last + 1].strip() and not fenced[last + 1]:
        if _ITEM.match(lines[last + 1]) or _HEADING.match(lines[last + 1]) or _COMMENT.match(lines[last + 1]):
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
    lines: list[str], fenced: list[str], begun: _Section, block: int, since: int | None = None
) -> tuple[str, ...]:
    """The words in a section, or `since` a line of it, that introduce what this block is in, from the outermost on.

    "Never do these:" has to go with each item that is divided from it, or the item says the opposite.
    """
    start = begun.start if since is None else since
    found: list[tuple[int, str]] = []  # from the innermost on: a block, and the words above it if they count
    outer: tuple[str, ...] = ()
    while True:
        while block + 1 < len(lines) and (not lines[block].strip() or _remark(lines, fenced, block)):
            block += 1  # a comment goes with what follows it
        if (start, block) in begun.known:
            outer = begun.known[start, block]
            break
        margin, index = _indent(lines[block]), block - 1
        item, code = _ITEM.match(lines[block]), fenced[block]
        group = "" if item or code else _paragraph(lines, fenced, start, block)[1]
        group = group if _introduces(group) else ""  # as "In production:"
        near = bool(code or group)
        while index >= start and (
            (aside := fenced[index] or not lines[index].strip() or _COMMENT.match(lines[index]))
            or _indent(lines[index]) > margin
            or _indent(lines[index]) == margin
            and _ITEM.match(lines[index])
        ):
            # Words introduce a list also behind code, and code only behind other code.
            near = near and bool(aside and (code or fenced[index] in ("", "-->")))
            index -= 1
        if index < start or _HEADING.match(lines[index]):
            break
        first, text = _paragraph(lines, fenced, start, index)
        inside = _ITEM.match(lines[first])
        text = _ITEM.sub("", text).strip()
        if first == begun.start and begun.level:
            text = _LABEL.sub("", text).strip()  # the title has it; elsewhere it can be the "**Never**" of the list
        told = (item or near) and _introduces(text) and re.search(r"\w", text)
        # Of the words above a group only those that forbid something count.
        found.append((block, _sentence(text) if told and (item or code or _FORBIDS.search(text)) else ""))
        # A second group, as "On a server:" after the list of "In production:", is under the same words as the first.
        if not (told or inside or group and _introduces(text) and _goes_on(group)):
            break
        block = first
    for block, words in reversed(found):
        outer = (*outer, words) if words else outer
        begun.known[start, block] = outer
    return outer


def _announced(
    lines: list[str], fenced: list[str], around: _Section, section: _Section, above: tuple[str, ...]
) -> tuple[str, ...]:
    """The words that introduce a heading or a label: those right before it, or those `above` the one beside it.

    Before a heading only words that forbid something count, as each title below would have them.
    """
    index = section.start - 1
    while index >= around.start and (not lines[index].strip() or _remark(lines, fenced, index)):
        index -= 1
    if index < around.start or fenced[index] or _HEADING.match(lines[index]):  # those above code introduce that code
        return above
    first, text = _paragraph(lines, fenced, around.start, index)
    if not _introduces(text) or _ITEM.match(lines[first]):
        return above
    if len(_sentences(text)) > 1 and re.search(r"\b(?:this|these|those)\W*[.!]\W*$", text):
        return above  # as in "It can fail. Never rely on this."
    at, group = first, text
    while above and _introduces(group):  # also "On a server:" can be under an "Always do these:" of its own
        if not _goes_on(group):
            above = ()
        index = at - 1
        while index > around.start and (not lines[index].strip() or _remark(lines, fenced, index)):
            index -= 1
        if index < around.start or fenced[index] or _HEADING.match(lines[index]):
            break
        at, group = _paragraph(lines, fenced, around.start, index)
    outer = _leads(lines, fenced, around, first) or above[:-1]
    if section.level < _LABEL_LEVEL and not _FORBIDS.search(" ".join((*outer, text))):
        return above
    return (*outer, _sentence(text))


def _pieces(
    lines: list[str],
    fenced: list[str],
    section: _Section,
    path: tuple[str, ...],
    limit: int,
    outer: Settings,
    begun: _Section | None = None,
    bare: tuple[str, ...] = (),
) -> list[tuple[tuple[str, ...], int, int, Settings]]:
    """The parts of a section, each with its titles. `begun` is the section whose text this one goes on with.

    `bare` is the path without the words that introduce a heading or a label in it.
    """
    begun = begun or section
    settings = section.settings.over(outer) if section.settings else outer
    # A heading alone is no piece: its words are in the titles below it. A label's line has text.
    own = section.start + (0 < section.level < _LABEL_LEVEL)
    has_text = not section.children or any(line.strip() for line in lines[own : section.own_end])
    under_one_title = section.level == 0 and len(section.children) == 1 and not has_text

    def complete(above: tuple[str, ...], first: int, block: int) -> bool:
        """Whether a block has just the words that introduce it, in a piece from `first` on that has those `above`."""
        return _leads(lines, fenced, begun, block) == (*above, *_leads(lines, fenced, begun, block, first))

    mixed = path != bare and any(child.freed for child in section.children)
    if _size(lines, section.start, section.end) <= limit and not (under_one_title or section.divided or mixed):
        under = _leads(lines, fenced, begun, section.start) if section.resumed else ()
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
                packed.append((_leads(lines, fenced, begun, start), start, end))
        result += [((*path, *leads), start, end, settings) for leads, start, end in packed]
    announced: tuple[str, ...] = ()
    level = 0  # what introduces a heading or a label holds for those of its kind beside it
    for child in section.children:
        if child.freed:
            path = bare
        if child.level >= _ITEM_LEVEL:
            leads = _leads(lines, fenced, begun, child.start)
        else:
            text = _paragraph(lines, fenced, child.start, child.start)[1]
            if child.resumed or child.level < level or _names_nothing(child.title) or _names_nothing(text):
                announced = ()  # "**Always**" is not for "Never do these:" above it
            leads = () if child.resumed else _announced(lines, fenced, section, child, announced)
            if leads != announced:
                announced, level = leads, child.level
        below = path if child.resumed else (*path, *leads, child.title)
        own_bare = bare if child.resumed else (*bare, child.title)
        result += _pieces(lines, fenced, child, below, limit, settings, begun if child.resumed else None, own_bare)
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
    for path, start, end, given in _pieces(lines, fenced, root, (name,), limit, Settings(), bare=(name,)):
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
            if prompt.source not in sources:
                continue  # it is of another split, as in a repository that is shared here
            if prompt.id not in paths:
                if prompt.id.split("/", 1)[0] == folder.name:
                    stray.append(prompt)
                continue
        elif prompt.id.split("/", 1)[0] != folder.name and prompt.source not in sources:
            if path in paths.values():
                raise LibraryError(f"{path} is in the way: it is {prompt.id}. Split {prompt.source} first")
            continue  # the split of its own source moves it back
        if prompt.id in old:
            raise LibraryError(f"{path}: the id {prompt.id} is already used by {old[prompt.id][0].path}; delete one of them")
        old[prompt.id] = (prompt, edited)

    # Settings go with the same text under the same id, then with the same text wherever its
    # id moved to, and only then with the id, where that text was changed and not moved.
    texts = {prompt.body for prompt in prompts}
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
