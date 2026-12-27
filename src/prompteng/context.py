"""The context an agent works in, such as its stage, role, task and situation.

A project names its own contexts in prompteng.toml, and a prompt says for which of their
values it is. Nothing here knows what they mean. A value also stands for everything below
it, so that a prompt for stage 2.3 goes with 2.3.1.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

Values = tuple[str, ...]
Context = dict[str, Values]
Where = tuple[tuple[str, Values], ...]  # as in a context: every name has to fit, with one of its values

LONGEST = 100  # characters that a line or an option may give for one name; more is a text, and not a value
SAYS = re.compile(r"[^\W_]")  # a phrase needs a letter or a digit, as only words are compared
NAME = re.compile(r"(?!(?:kind|rule|when|like|always)$)[a-z][a-z0-9_-]*")


class ContextError(Exception):
    """A context, or a prompt's settings, that cannot be read."""


def clip(text: str, most: int) -> str:
    return text if len(text) <= most else text[: most - 1] + "…"


def _values(text: str) -> Values:
    return tuple(dict.fromkeys(part.strip() for part in text.split(",") if part.strip()))


def _named(name: str, names: Iterable[str]) -> str:
    if name in names:
        return name
    known = ", ".join(names) or "none"
    raise ContextError(f"{name!r} is not a context of this project; [context] in prompteng.toml names {known}")


def from_pairs(pairs: Mapping[str, str], names: Iterable[str]) -> Context:
    """What changes in the context, such as another stage. `situation=` with nothing after it ends one."""
    for name, text in pairs.items():
        if len(text) > LONGEST:
            raise ContextError(f"{name}: give a short name of at most {LONGEST} characters, and not a text")
    return {_named(name, names): _values(text) for name, text in pairs.items()}


def from_message(message: str, labels: Mapping[str, str]) -> Context:
    """What changes by the lines at the top of a message, such as `ROLE: Builder (lead)`.

    Only there, because a text that someone pasted further down must not change an agent's role. So
    the first line has to be one of them, and up to the last one there is nothing but labels of one word.
    """
    names = {label.lower(): name for name, label in labels.items() if label}
    found: dict[str, str] = {}
    for line in message.lstrip().splitlines():
        label, colon, text = line.partition(":")
        name = names.get(label.strip().lower())
        if not colon or not name and not (found and re.fullmatch(r"\s*[\w-]+", label)):
            break
        if name:
            # What follows the value is for people: "2.3.1 - Implementation", "Builder (lead)".
            # A whole task written on that line would come back in front of every message, so it is cut.
            value = re.split(r"\s[-–—]\s", re.sub(r"\([^()]*\)", "", text), maxsplit=1)[0]
            found[name] = clip(f"{found[name]},{value.strip()}" if name in found else value.strip(), LONGEST)
    return {name: _values(text) for name, text in found.items()}


def follow(context: Context, changes: Context, within: Mapping[str, Values]) -> Context:
    """The context after some changes. What lies within something that is now another one ends with it.

    So a new stage does not go on with the retries of the one before, unless it is given the same situation again.
    """

    def plain(values: Values) -> set[str]:
        return {value.lower() for value in values}

    moved = [name for name, values in changes.items() if plain(context.get(name, values)) != plain(values)]
    for name in moved:  # grows, as what ends can hold others
        for inner, outer in within.items():
            if name in outer and context.get(inner) and inner not in changes:
                changes = changes | {inner: ()}
                moved.append(inner)
    return context | changes


def _covers(wanted: str, value: str) -> bool:
    return f"{value.lower()}.".startswith(f"{wanted.lower()}.")


def fits(where: Where, context: Context) -> bool | None:
    """Whether a prompt goes with a context. None when it may, because the context does not say a name.

    That differs from a name without a value, which says that there is none.
    """
    if any(
        name in context and not any(_covers(wanted, value) for wanted in values for value in context[name])
        for name, values in where
    ):
        return False
    return True if all(name in context for name, _ in where) else None


def known_values(wheres: Iterable[Where]) -> Context:
    """Every value that some prompt is for."""
    known: dict[str, set[str]] = {}
    for where in wheres:
        for name, values in where:
            known.setdefault(name, set()).update(values)
    return {name: tuple(sorted(values)) for name, values in known.items()}


def unmatched(context: Context, known: Context) -> Context:
    """The values that no prompt is for, though there are prompts for others of that name: a slip, most likely."""
    missed = {
        name: tuple(value for value in values if not any(_covers(wanted, value) for wanted in known[name]))
        for name, values in context.items()
        if name in known
    }
    return {name: values for name, values in missed.items() if values}


def describe(context: Context | Where) -> str:
    pairs = context.items() if isinstance(context, dict) else context
    return " ".join(f"{name}={','.join(values)}" for name, values in pairs if values)


@dataclass(frozen=True)
class Settings:
    """What a source file says about one of its sections."""

    where: Where = ()
    kind: str = ""
    rule: str = ""
    when: Values = ()
    like: Values = ()
    always: bool = False

    def over(self, outer: Settings) -> Settings:
        """These settings inside a section that has others."""
        return Settings(
            tuple((dict(outer.where) | dict(self.where)).items()),
            self.kind or outer.kind,
            self.rule or outer.rule,
            self.when or outer.when,
            self.like or outer.like,
            self.always or outer.always,
        )


def read_settings(text: str, names: Iterable[str]) -> Settings:
    """`stage=2.3 role=Builder,Verifier kind=guardrail always when="ship it"`, in any order."""
    where: dict[str, Values] = {}
    words, always = {"kind": "", "rule": ""}, False
    phrases: dict[str, list[str]] = {"when": [], "like": []}
    try:
        parts = shlex.split(text)
    except ValueError as error:
        raise ContextError(f"{text!r}: {error}") from error
    for part in parts:
        name, equals, value = part.partition("=")
        if part == "always":
            always = True
        elif not equals or not _values(value):
            raise ContextError(f"{part!r} is not a setting; write NAME=VALUE, or always")
        elif name in words:
            if words[name]:
                raise ContextError(f"{part!r}: a section has one {name}, and this one is {words[name]!r} already")
            words[name] = value
        elif name in phrases:
            if not SAYS.search(value):
                raise ContextError(f"{part!r}: only words are compared, and this has no letter or digit")
            phrases[name].append(value)
        else:
            # A name that is given twice has the values of both, as with `-c`.
            where[_named(name, names)] = tuple(dict.fromkeys((*where.get(name, ()), *_values(value))))
    when, like = tuple(phrases["when"]), tuple(phrases["like"])
    return Settings(tuple(where.items()), words["kind"], words["rule"], when, like, always)
