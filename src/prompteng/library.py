"""The prompt record, and the folder of files that holds the prompts.

A prompt is one Markdown file. Its TOML front matter, between `+++` lines, says
what it is and where it came from; its body is the text an agent reads.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path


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

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.body.encode()).hexdigest()[:16]


_FIELDS = {"id": str, "title": str, "source": str, "lines": list, "when": list, "always": bool, "digest": str}


def dump(prompt: Prompt) -> str:
    # A JSON string or array of strings is also a valid TOML one.
    def text(value: object) -> str:
        return json.dumps(value, ensure_ascii=False)

    return "\n".join(
        [
            "+++",
            f"id = {text(prompt.id)}",
            f"title = {text(prompt.title)}",
            f"when = {text(list(prompt.when))}",
            f"always = {text(prompt.always)}",
            f"source = {text(prompt.source)}",
            f"lines = {text(list(prompt.lines))}",
            f"digest = {text(prompt.digest)}",
            "+++",
            "",
            prompt.body,
            "",
        ]
    )


def is_prompt(path: Path) -> bool:
    """Whether a file is meant as a prompt, even a damaged one. A README beside them is not."""
    with path.open(encoding="utf-8-sig", errors="replace") as file:
        start = file.read(2000)
    return start.lstrip().startswith("+++") or "\ndigest = " in start


def load_file(path: Path) -> tuple[Prompt, bool]:
    """Read one prompt, and whether its body was edited since it was split."""
    text = path.read_text(encoding="utf-8-sig")
    if not text.startswith("+++\n") or "\n+++\n" not in text[3:]:
        raise LibraryError(f"{path}: no front matter between +++ lines")
    head, body = text[4:].split("\n+++\n", 1)
    try:
        fields = tomllib.loads(head)
    except tomllib.TOMLDecodeError as error:
        raise LibraryError(f"{path}: {error}") from error
    if unknown := sorted(fields.keys() - _FIELDS.keys()):
        raise LibraryError(f"{path}: unknown field {', '.join(unknown)}")
    for name, kind in _FIELDS.items():
        if name not in fields:
            raise LibraryError(f"{path}: {name} is missing")
        if not isinstance(fields[name], kind):
            raise LibraryError(f"{path}: {name} has the wrong type")
    lines, when = fields["lines"], fields["when"]
    if len(lines) != 2 or not all(isinstance(n, int) for n in lines):
        raise LibraryError(f"{path}: lines must be two line numbers")
    if not all(isinstance(phrase, str) and phrase.strip() for phrase in when):
        raise LibraryError(f"{path}: when must be a list of words or phrases")
    prompt = Prompt(
        id=fields["id"],
        title=fields["title"],
        source=fields["source"],
        lines=(lines[0], lines[1]),
        body=body.strip("\n"),
        when=tuple(when),
        always=fields["always"],
        path=str(path),
    )
    return prompt, prompt.digest != fields["digest"]


def load(folder: Path) -> list[Prompt]:
    """Every prompt of the library, in the order of source and line."""
    if not folder.is_dir():
        raise LibraryError(f"{folder}: no such folder; make one with `prompteng split FILE`")
    prompts = [load_file(path)[0] for path in sorted(folder.rglob("*.md")) if is_prompt(path)]
    seen: dict[str, str] = {}
    for prompt in prompts:
        if prompt.id in seen:
            raise LibraryError(f"{prompt.path}: the id {prompt.id} is already used by {seen[prompt.id]}")
        seen[prompt.id] = prompt.path
    return sorted(prompts, key=lambda p: (p.source, p.lines, p.id))
