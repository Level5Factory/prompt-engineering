"""`prompteng.toml`: where the prompts are, how many go in, and which verifier to ask."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FILE = "prompteng.toml"


class ConfigError(Exception):
    """A setting that is missing, misspelt or of the wrong type."""

    deny = False  # the file asks for steps to be denied when they cannot be verified


@dataclass(frozen=True)
class Config:
    root: Path  # the folder of prompteng.toml; paths are relative to it, and the verifier runs in it
    library: Path
    budget: int = 8000
    limit: int = 5
    verifier: tuple[str, ...] = ()  # the command; empty when none is configured
    timeout: float = 2.0
    unavailable: str = "allow"  # what a verifier that gives no answer means: "allow" or "deny"
    chosen: bool = False  # read from a file, and not just the defaults
    given: str = ""  # that file, when it was named on the command line and not found


def _take(table: dict, name: str, kind: type | tuple[type, ...], default: object, where: str) -> Any:
    value = table.pop(name, default)
    if not isinstance(value, kind) or isinstance(value, bool):
        raise ConfigError(f"{where}: {name} has the wrong type")
    return value


def read(path: Path) -> Config:
    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    try:
        return _parse(path, text)
    except ConfigError as error:
        # A slip anywhere in the file must not turn "deny" into "allow".
        error.deny = bool(re.search(r"""unavailable["']?\s*=\s*["']+deny""", text))
        raise


def _parse(path: Path, text: str) -> Config:
    try:
        text.encode()
        table = tomllib.loads(text)
    except (UnicodeEncodeError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"{path}: {error}") from error
    where = str(path)
    library = _take(table, "library", str, "prompts", where)
    budget = _take(table, "budget", int, Config.budget, where)
    limit = _take(table, "limit", int, Config.limit, where)
    verifier = _take(table, "verifier", dict, {}, where)
    command = _take(verifier, "command", list, [], f"{where} [verifier]")
    timeout = _take(verifier, "timeout", (int, float), Config.timeout, f"{where} [verifier]")
    unavailable = _take(verifier, "unavailable", str, Config.unavailable, f"{where} [verifier]")
    if unknown := [*table, *(f"verifier.{name}" for name in verifier)]:
        raise ConfigError(f"{where}: unknown setting {', '.join(unknown)}")
    if budget < 1000 or limit < 0 or timeout <= 0:
        raise ConfigError(f"{where}: budget must be 1000 or more, limit 0 or more, and timeout above 0")
    if not all(isinstance(part, str) for part in command):
        raise ConfigError(f"{where} [verifier]: command must be a list of strings")
    if unavailable not in ("allow", "deny"):
        raise ConfigError(f'{where} [verifier]: unavailable must be "allow" or "deny"')
    if unavailable == "deny" and not command:
        raise ConfigError(f'{where} [verifier]: unavailable = "deny" needs a command')
    root = path.resolve().parent
    return Config(root, root / library, budget, limit, tuple(command), float(timeout), unavailable, True)


def find(start: Path) -> Config:
    """The settings of the nearest folder that has them, from `start` upwards; else the defaults."""
    start = start.resolve()
    for folder in (start, *start.parents):
        if (folder / FILE).is_file():
            return read(folder / FILE)
    return Config(start, start / "prompts")
