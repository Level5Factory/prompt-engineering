"""`prompteng.toml`: where the prompts are, how many go in, and which verifier to ask."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from .context import NAME
from .library import holds_prompts
from .message import Way, way

FILE = "prompteng.toml"
DEFAULT_LIBRARY = "prompts"


class ConfigError(Exception):
    """A setting that is missing, misspelt or of the wrong type."""

    deny = False  # the file asks for steps to be denied when they cannot be verified


@dataclass(frozen=True)
class Config:
    root: Path  # the folder of prompteng.toml; paths are relative to it, and the verifier runs in it
    libraries: tuple[Path, ...]  # the folders of prompts: the project's own, then those it shares
    budget: int = 8000
    limit: int = 5
    verifier: tuple[str, ...] = ()  # the command; empty when none is configured
    timeout: float = 2.0
    unavailable: str = "allow"  # what a verifier that gives no answer means: "allow" or "deny"
    keep: tuple[str, ...] = ()  # variables that the verifier needs although they look like a secret
    contexts: dict[str, str] = field(default_factory=dict)  # each with the line in a message that gives it
    within: dict[str, tuple[str, ...]] = field(default_factory=dict)  # those that end when one of these changes
    words: tuple[Way, ...] = ()  # in a message that is markup: the elements whose words choose prompts
    speakers: tuple[Way, ...] = ()  # and those whose first lines may give the context
    given: str = ""  # what `--config` needs to find this project again from another folder
    project: str = ""  # the project's name, in a session that holds several

    @property
    def library(self) -> Path:
        """The project's own prompts, where `split` writes."""
        return self.libraries[0]


# A line that gives a setting the value "deny", also with a slip in its name, its sign or what is around the value.
# Or one that gives `unavailable` another value than "allow", which can be a slip in "deny".
_CLOSES = re.compile(
    r"""^[ \t]*(?:[^#\s].*[=:]\s*|["'\w.-]+(?=[^\w#,]))[^\w#,\n]*deny"""
    r"""|^(?:[^#\n]*[{,.])?[ \t]*["']?unavailable\b(?![^\w\n]*(?-i:allow)[ \t]*(?:["'#,}]|$))""",
    re.MULTILINE | re.IGNORECASE,
)
# A command, if it is whole. It can have a program or an option of that name, which closes nothing.
_COMMAND = re.compile(r"""\bcommand["']?\s*=\s*\[(?:[\s,]|"[^"\n]*"|'[^'\n]*')*\]""")


def _take(table: dict, name: str, kind: type | tuple[type, ...], default: object, where: str) -> Any:
    value = table.pop(name, default)
    if not isinstance(value, kind) or isinstance(value, bool):
        raise ConfigError(f"{where}: {name} has the wrong type")
    return value


def _ways(table: dict, name: str, where: str) -> tuple[Way, ...]:
    value = _take(table, name, (str, list), [], where)
    texts = [value] if isinstance(value, str) else value
    ways = [way(text) if isinstance(text, str) else None for text in texts]
    if None in ways:
        raise ConfigError(f'{where}: {name} names elements from the outermost on, as in "delivery/note[from=owner]"')
    return tuple(each for each in ways if each)


def read(path: Path) -> Config:
    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    try:
        return _parse(path, text)
    except ConfigError as error:
        # A slip anywhere in the file must not turn "deny" into "allow".
        # In UTF-16, which TOML does not allow, a zero stands between its letters.
        error.deny = bool(_CLOSES.search(_COMMAND.sub("", text.replace("\0", ""))))
        raise


def named(path: Path, above: bool = False) -> Config:
    """The settings that `--config` names, by their file or by the project's folder.

    A folder with prompts of its own is a project of its own, also without settings. With `above` those of a
    folder above it count for it all the same, as for a session that begins there.
    """
    path = path.resolve()
    if not path.is_dir():
        return replace(read(path), given=str(path))
    # A slip in the settings above stops this folder as well: they may bring in its prompts, and may say "deny".
    config, own = find(path), path / DEFAULT_LIBRARY
    if not above and config.root != path and own not in config.libraries and holds_prompts(own):
        config = Config(path, (own,))
    return replace(config, given=str(config.root))


def _parse(path: Path, text: str) -> Config:
    try:
        text.encode()
        table = tomllib.loads(text)
    except (UnicodeEncodeError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"{path}: {error}") from error
    where = str(path)
    library = _take(table, "library", (str, list), DEFAULT_LIBRARY, where)
    budget = _take(table, "budget", int, Config.budget, where)
    limit = _take(table, "limit", int, Config.limit, where)
    verifier = _take(table, "verifier", dict, {}, where)
    command = _take(verifier, "command", list, [], f"{where} [verifier]")
    timeout = _take(verifier, "timeout", (int, float), Config.timeout, f"{where} [verifier]")
    unavailable = _take(verifier, "unavailable", str, Config.unavailable, f"{where} [verifier]")
    keep = _take(verifier, "keep", list, [], f"{where} [verifier]")
    named = _take(table, "context", dict, {}, where)
    markup = _take(table, "message", dict, {}, where)
    words, speakers = (_ways(markup, name, f"{where} [message]") for name in ("words", "context"))
    if unknown := [*table, *(f"verifier.{name}" for name in verifier), *(f"message.{name}" for name in markup)]:
        raise ConfigError(f"{where}: unknown setting {', '.join(unknown)}")
    folders = [library] if isinstance(library, str) else library
    if not folders or not all(isinstance(folder, str) for folder in folders):
        raise ConfigError(f"{where}: library must be a folder, or a list of folders")
    if budget < 1000 or limit < 0 or timeout <= 0:
        raise ConfigError(f"{where}: budget must be 1000 or more, limit 0 or more, and timeout above 0")
    for name, value in {"command": command, "keep": keep}.items():
        if not all(isinstance(part, str) for part in value):
            raise ConfigError(f"{where} [verifier]: {name} must be a list of strings")
    if unavailable not in ("allow", "deny"):
        raise ConfigError(f'{where} [verifier]: unavailable must be "allow" or "deny"')
    if unavailable == "deny" and not command:
        raise ConfigError(f'{where} [verifier]: unavailable = "deny" needs a command')
    contexts: dict[str, str] = {}
    within: dict[str, tuple[str, ...]] = {}
    for name, value in named.items():
        if not NAME.fullmatch(name) or not isinstance(value, str | dict):
            raise ConfigError(f'{where} [context]: {name} cannot be used; write it as in stage = "STAGE"')
        each = dict(value) if isinstance(value, dict) else {"label": value}
        contexts[name] = _take(each, "label", str, "", f"{where} [context] {name}")
        outer = _take(each, "within", (str, list), [], f"{where} [context] {name}")
        within[name] = (outer,) if isinstance(outer, str) else tuple(outer)
        if each or not all(isinstance(other, str) and other in named and other != name for other in within[name]):
            raise ConfigError(
                f"{where} [context]: {name} cannot be used; it takes a label, and within, which names others from here"
            )
    labels = [label.lower() for label in contexts.values() if label]
    if wrong := [label for label in labels if label != label.strip() or ":" in label or labels.count(label) > 1]:
        raise ConfigError(
            f"{where} [context]: no line can give {wrong[0]!r}; each label is for one name, and has no colon"
        )
    root = path.resolve().parent
    libraries = tuple(root / folder for folder in folders)
    return Config(
        root,
        libraries,
        budget,
        limit,
        tuple(command),
        float(timeout),
        unavailable,
        tuple(keep),
        contexts=contexts,
        within=within,
        words=words,
        speakers=speakers,
    )


def nearest(start: Path) -> Path | None:
    """The settings file of the nearest folder that has one, from `start` upwards."""
    return next((folder / FILE for folder in (start, *start.parents) if (folder / FILE).is_file()), None)


def find(start: Path) -> Config:
    """The settings of the nearest folder that has them, from `start` upwards; else the defaults."""
    start = start.resolve()
    file = nearest(start)
    return read(file) if file else Config(start, (start / DEFAULT_LIBRARY,))
