"""A message that a program hands over in markup, and which of its words count.

Such a program puts what a person wrote between texts of its own, as in
`<delivery><note from="owner">Ship it.</note></delivery>`. Its tags are not words of
the request. Whose lines may set an agent's role is for the project's settings to say,
because anybody can write a tag, and only that program knows who wrote what.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

_ATTRIBUTE = r"""([\w:.-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'))?"""
_TAG = re.compile(rf"<(/?)([A-Za-z][\w:.-]*)((?:\s+{_ATTRIBUTE})*)\s*(/?)>")
_WANTED = r"""\[([\w:.-]+)=(?:"([^"\]]*)"|'([^'\]]*)'|([^"'\]][^\]]*|))\]"""
_STEP = re.compile(rf"([A-Za-z][\w:.-]*)((?:{_WANTED})*)")

Step = tuple[str, dict[str, str]]  # the name of an element, and the attributes that it must have
Way = tuple[Step, ...]  # from the outermost element to the one that is meant


def way(text: str) -> Way | None:
    """`delivery/note[from=owner]` as the elements it names, or None if it cannot be read.

    The value may stand in quotes.
    """
    steps = re.split(r"/(?![^\[]*\])", text)
    found = [_STEP.fullmatch(step) for step in steps]
    if not all(found):
        return None
    return tuple(
        (each[1], {name: one or two or bare for name, one, two, bare in re.findall(_WANTED, each[2])})
        for each in found
        if each
    )


@dataclass(frozen=True)
class _Element:
    name: str
    attributes: dict[str, str]
    text: str  # what is between its tags, as it stands
    start: int


def _elements(text: str, single: bool = False) -> tuple[list[_Element], set[str]]:
    """The elements that stand directly in a text, and the names whose tags do not pair up in it.

    What is inside an element is not looked at, so a tag that somebody quotes in a note is a part of that note.
    With `single` an empty one that is written as `<note/>` counts as well.
    """
    tags = list(_TAG.finditer(text))
    ends: dict[int, re.Match[str]] = {}
    begun: dict[str, list[int]] = {}
    torn = set()
    for tag in tags:
        if tag[1]:
            if begun.get(tag[2]):
                ends[begun[tag[2]].pop()] = tag
            else:
                torn.add(tag[2])
        elif not tag[tag.re.groups]:
            begun.setdefault(tag[2], []).append(tag.start())
    torn |= {name for name, starts in begun.items() if starts}
    found, after = [], 0
    for tag in tags:
        whole = tag if single and tag[tag.re.groups] and not tag[1] else None
        if tag.start() >= after and (end := ends.get(tag.start(), whole)):
            given = {name: html.unescape(one or two) for name, one, two in re.findall(_ATTRIBUTE, tag[3])}
            found.append(_Element(tag[2], given, text[tag.end() : end.start()], tag.start()))
            after = end.end()
    return found, torn


def _at(text: str, steps: Way) -> list[str]:
    """What the elements at the end of a way hold. Nothing where a tag too many could make one text pass for another."""
    (name, wanted), *deeper = steps
    found, torn = _elements(text, single=True)
    if name in torn:
        return []
    texts = [each.text for each in found if each.name == name and wanted.items() <= each.attributes.items()]
    return [found for inner in texts for found in _at(inner, tuple(deeper))] if deeper else texts


@dataclass(frozen=True)
class Said:
    """What a message says to this tool."""

    words: str  # they choose prompts
    tops: tuple[str, ...]  # texts whose first lines may give the context


def read(message: str, words: tuple[Way, ...] = (), context: tuple[Way, ...] = ()) -> Said:
    """A message as it was typed is all a person's. In markup, `words` and `context` say where to look.

    Where `words` finds nothing, all of its text counts, but no tag. A person can also type some markup. So where
    neither is set only a message that begins with a tag counts as a program's. Where one is, any tag is enough: a
    torn one must not open what the settings close. A CDATA section hides its tags from a program that knows XML, and
    not from this one, so beside it nothing gives the context.
    """

    def texts(ways: tuple[Way, ...]) -> tuple[str, ...]:
        return tuple(html.unescape(text) for each in ways for text in _at(message, each))

    asked, found = texts(words), _elements(message)[0]
    markup = _TAG.search(message) if words or context else _TAG.match(message.lstrip())
    tops = (message,) if not markup else () if "<![CDATA[" in message else texts(context)
    return Said("\n\n".join(asked) if asked else (html.unescape(_TAG.sub(" ", message)) if found else message), tops)
