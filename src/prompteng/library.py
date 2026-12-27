"""The prompt record, and the folder of files that holds the prompts.

A prompt is one Markdown file. Its TOML front matter, between `+++` lines, says
what it is and where it came from; its body is the text an agent reads.
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from .context import NAME, SAYS, Where

SEPARATOR = " > "  # between the headings in a title
_NOISE = re.compile("[\0\ufffd]")  # all that sets UTF-16, which some programs save in, apart when it is read as UTF-8


class LibraryError(Exception):
    """A prompt file, or the library as a whole, that cannot be used."""


@dataclass(frozen=True)
class Prompt:
    id: str
    title: str
    source: str
    lines: tuple[int, int]  # first and last line in the source, counted from 1
    body: str
    when: tuple[str, ...] = ()  # words or phrases that always bring this prompt in
    always: bool = False  # goes with every message
    path: str = ""  # where the prompt file is; empty before it is written
    where: Where = ()  # the contexts it is for; empty for all
    kind: str = ""  # such as guardrail or check, in the project's own words
    rule: str = ""  # the verifier's rule that enforces it, if one does
    from_source: bool = False  # the source says all of this, so nothing that is set here is kept
    overruled: bool = False  # somebody has set something here all the same
    max: int = 0  # the size it was split for, if that was not the usual one
    like: tuple[str, ...] = ()  # messages that it is for: their words help to find it, and no agent is shown them

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.body.encode()).hexdigest()[:16]

    @property
    def settings_digest(self) -> str:
        settings = [self.when, self.always, self.where, self.kind, self.rule]
        if self.like:  # it came later, and a prompt without it keeps the digest that was written for it before
            settings.append(self.like)
        return hashlib.sha256(json.dumps(settings).encode()).hexdigest()[:16]

    @property
    def purpose(self) -> dict[str, object]:
        """What it is for, as an agent and the verifier are told. Only what is set."""
        fields = {"for": {name: list(values) for name, values in self.where}, "kind": self.kind, "rule": self.rule}
        return {name: value for name, value in fields.items() if value}

    @property
    def topic(self) -> str:
        """The nearest heading or label; empty where there is none."""
        return topic(self.title.split(SEPARATOR))

    @property
    def label(self) -> str:
        """The title from its topic on, for a list of prompts."""
        parts = self.title.split(SEPARATOR)
        start = max((index for index, part in enumerate(parts) if part == self.topic), default=0)
        return SEPARATOR.join(parts[start:])


def topic(titles: Sequence[str]) -> str:
    """The last of these that is a heading or a label. One with a colon only introduces what is under it."""
    return next((title for title in reversed(titles) if not title.endswith(":")), "")


_FIELDS = {"id": str, "title": str, "source": str, "lines": list, "when": list, "always": bool, "digest": str}
_OPTIONAL = {"for": dict, "kind": str, "rule": str, "from_source": str, "max": int, "like": list}


def dump(prompt: Prompt) -> str:
    # A JSON string or array of strings is also a valid TOML one.
    def text(value: object) -> str:
        return json.dumps(value, ensure_ascii=False)

    conditions = ", ".join(f"{name} = {text(list(values))}" for name, values in prompt.where)
    return "\n".join(
        [
            "+++",
            f"id = {text(prompt.id)}",
            f"title = {text(prompt.title)}",
            f"when = {text(list(prompt.when))}",
            *([f"like = {text(list(prompt.like))}"] if prompt.like else []),
            f"always = {text(prompt.always)}",
            *([f"for = {{ {conditions} }}"] if conditions else []),
            *([f"kind = {text(prompt.kind)}"] if prompt.kind else []),
            *([f"rule = {text(prompt.rule)}"] if prompt.rule else []),
            *([f"from_source = {text(prompt.settings_digest)}"] if prompt.from_source else []),
            f"source = {text(prompt.source)}",
            f"lines = {text(list(prompt.lines))}",
            *([f"max = {prompt.max}"] if prompt.max else []),
            f"digest = {text(prompt.digest)}",
            "+++",
            "",
            prompt.body,
            "",
        ]
    )


def _start(path: Path) -> str:
    """The first characters of a file, and all of its front matter if it has any."""
    with path.open(encoding="utf-8-sig", errors="replace") as file:
        text = _NOISE.sub("", file.read(2000))
        if text.lstrip().startswith("+++"):
            while "\n+++" not in text.lstrip() and (line := file.readline()):
                text += _NOISE.sub("", line)
        return text


def is_prompt(path: Path) -> bool:
    """Whether a file is meant as a prompt, even a damaged one. A README beside them is not."""
    top = _start(path).lstrip().splitlines()[:3]  # a merge can put a line of its own above the first one
    return any(re.match(r"\+\+\+|(id|title|when|always|source|lines|digest) = ", line) for line in top)


def holds_prompts(folder: Path) -> bool:
    """Whether `split` wrote a prompt somewhere in this folder. Another tool may use the same name.

    A damaged line does not hide a prompt: two of the fields that others do not have are enough.
    """
    files = (path for path in folder.rglob("*.md") if path.is_file()) if folder.is_dir() else ()
    heads = (_start(path).split("\n+++", 1)[0] for path in files)
    return any(len(set(re.findall(r"^(digest|lines|source|always|when) = ", head, re.MULTILINE))) > 1 for head in heads)


def load_file(path: Path) -> tuple[Prompt, bool]:
    """Read one prompt, and whether its body was edited since it was split."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise LibraryError(f"{path}: {error}") from error
    if not text.startswith("+++\n") or "\n+++\n" not in text[3:]:
        raise LibraryError(f"{path}: no front matter between +++ lines")
    head, body = text[4:].split("\n+++\n", 1)
    try:
        fields = tomllib.loads(head)
    except tomllib.TOMLDecodeError as error:
        raise LibraryError(f"{path}: {error}") from error
    if unknown := sorted(fields.keys() - _FIELDS.keys() - _OPTIONAL.keys()):
        raise LibraryError(f"{path}: unknown field {', '.join(unknown)}")
    for name, kind in _FIELDS.items():
        if name not in fields:
            raise LibraryError(f"{path}: {name} is missing")
        if not isinstance(fields[name], kind):
            raise LibraryError(f"{path}: {name} has the wrong type")
    for name, kind in _OPTIONAL.items():
        if not isinstance(fields.get(name, kind()), kind):
            raise LibraryError(f"{path}: {name} has the wrong type")
    lines, where = fields["lines"], fields.get("for", {})
    if len(lines) != 2 or not all(isinstance(n, int) for n in lines):
        raise LibraryError(f"{path}: lines must be two line numbers")
    for name in ("when", "like"):
        if not all(isinstance(phrase, str) and SAYS.search(phrase) for phrase in fields.get(name, ())):
            raise LibraryError(f"{path}: {name} must be a list of words or phrases")
    if not all(
        NAME.fullmatch(name) and isinstance(values, list) and values and all(isinstance(v, str) for v in values)
        for name, values in where.items()
    ):
        raise LibraryError(f'{path}: for must name contexts with lists of values, as in {{ stage = ["release"] }}')
    prompt = Prompt(
        id=fields["id"],
        title=fields["title"],
        source=fields["source"],
        lines=(lines[0], lines[1]),
        body=body.strip("\n"),
        when=tuple(fields["when"]),
        always=fields["always"],
        path=str(path),
        where=tuple((name, tuple(values)) for name, values in where.items()),
        kind=fields.get("kind", ""),
        rule=fields.get("rule", ""),
        from_source="from_source" in fields,
        max=fields.get("max", 0),
        like=tuple(fields.get("like", ())),
    )
    prompt = replace(prompt, overruled=fields.get("from_source", prompt.settings_digest) != prompt.settings_digest)
    return prompt, prompt.digest != fields["digest"]


def by_id(prompts: Iterable[Prompt], ids: Iterable[str] = ()) -> dict[str, Prompt]:
    """The prompts under their ids. Those that somebody asked for have to be among them."""
    found = {prompt.id: prompt for prompt in prompts}
    if unknown := [name for name in ids if name not in found]:
        raise LibraryError(f"no prompt named {', '.join(unknown)}")
    return found


def missing(folder: Path, *shared: Path) -> str:
    """Says which shared folders hold no prompts, so that their absence is not taken for silence."""
    empty = [str(each) for each in shared if not holds_prompts(each)]
    if not empty:
        return ""
    return f"No prompts in {', '.join(empty)}. If it is a Git submodule, run `git submodule update --init`."


def load(folder: Path, *shared: Path) -> list[Prompt]:
    """Every prompt of the project's own folder and of those it shares, by source and line."""
    if not folder.is_dir():
        raise LibraryError(f"{folder}: no such folder; make one with `prompteng split FILE`")
    files = [path for each in (folder, *shared) for path in sorted(each.rglob("*.md"))]
    prompts = [load_file(path)[0] for path in files if is_prompt(path)]
    seen: dict[str, str] = {}
    for prompt in prompts:
        if prompt.id in seen:
            raise LibraryError(
                f"{prompt.path}: the id {prompt.id} is already used by {seen[prompt.id]}; split with --name"
            )
        seen[prompt.id] = prompt.path
    return sorted(prompts, key=lambda p: (p.source, p.lines, p.id))
