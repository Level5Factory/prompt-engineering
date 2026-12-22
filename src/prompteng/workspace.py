"""The projects of a session that runs in the folder above them, and in which of them the agent works."""

from __future__ import annotations

import os
import re
from collections import deque
from collections.abc import Iterable, Iterator
from contextlib import suppress
from itertools import islice
from pathlib import Path

from .config import DEFAULT_LIBRARY, FILE, ConfigError, find, nearest
from .library import holds_prompts
from .session import add_lines, read_lines, state_file

_OWN = ["."]  # what is kept in place of the projects, where the session's own folder is the one
TRUST = "PROMPTENG_TRUST"  # names the folders whose projects may run their verifiers in a session above them
_QUOTED = re.compile(r"""["']([^"'\n]+)["']""")
_BARE = re.compile(r"""[^\s"'`;|&(){}<>=,:]+""")
_LONGEST_PATH = 4096  # a longer text is most likely what a file is to hold
_LOOKED_AT = 20_000  # characters of a command: this runs at every action
_FIELDS = 200  # texts of one tool's input, for the same reason


def _uses_prompteng(folder: Path, above: bool = False) -> bool:
    """Whether a folder has settings, also `above` it, or prompts."""
    try:
        return bool(nearest(folder) if above else (folder / FILE).is_file()) or holds_prompts(folder / DEFAULT_LIBRARY)
    except OSError:
        return True  # it cannot be read, so it is asked like the others, and says why


def _only_prompts_of(folder: Path, taken: set[Path]) -> bool:
    """Whether it has no settings, and its prompts are among those that another project has `taken` already."""
    try:
        return not (folder / FILE).is_file() and (folder / DEFAULT_LIBRARY).resolve() in taken
    except (OSError, RuntimeError):  # closed to us, or a link that leads to itself
        return False


def _approved() -> list[Path]:
    """The folders whose projects may run their commands, by the person's own word."""
    return [Path(name).expanduser().resolve() for name in os.environ.get(TRUST, "").split(os.pathsep) if name]


def trusted(project: Path) -> bool:
    return any(project.resolve().is_relative_to(folder) for folder in _approved())


def touched(project: Path, text: str) -> bool:
    """Whether a message names a project's folder. `app.py` is a file, and does not name `app`."""
    return bool(re.search(rf"(?<![\w-]){re.escape(project.name)}(?![\w-]|\.(?!git\b)\w)", text, re.IGNORECASE))


def _texts(name: str, value: object) -> Iterator[tuple[str, str]]:
    """Every text in what a tool was given, also in lists and objects, with the name it stands under."""
    waiting = deque([(name, value)])
    while waiting:
        name, value = waiting.popleft()
        if isinstance(value, str):
            yield name, value
        elif isinstance(value, dict):
            waiting.extend(value.items())
        elif isinstance(value, list):
            waiting.extend((name, each) for each in value)


def _paths(text: str, folder: Path) -> set[str]:
    """Every path that what a tool was given can mean, seen from the folder it ran in."""
    found = set()
    for each in {text, *_QUOTED.findall(text), *_BARE.findall(text)}:
        with suppress(ValueError):  # `~` and then what no user's name can hold
            each = os.path.expanduser(each)
        found.add(os.path.normpath(os.path.join(folder, each)).lower())
    return found


class Workspace:
    """The session's projects: its own folder, or else those right below it.

    The agent can fetch any repository later. What is in that one is no instruction to it, and to
    approve the folder that holds them all does not approve that one. Naming its own folder does.
    So a file of JSON lines keeps which were there when the session began. It is only ever added
    to, and also says in which of them the agent works, and which had a verifier. A session that
    began in a project stays with that one, as another branch can take its settings away for a while.
    One that began above several stays with those, and settings that appear above them come in addition.
    """

    def __init__(self, folder: Path, payload: dict, settings: Path | None = None) -> None:
        self.folder = folder
        self._settings = settings
        self._given = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or folder)
        name = payload.get("session_id", "")
        self._file = state_file(name, f"below {settings or folder}") if name else None
        self.had: dict[str, str] = {}  # the projects with a verifier in this session, each with its `unavailable`
        self.uncompacted: list[str] = []  # those that were not there when the agent's memory was compacted
        self._known: list[str] | None = None
        self._now: list[str] = []  # where the agent has worked since the last message, or that message named
        self._before: list[str] = []  # the same for the last message before it that has any
        try:
            if self._file and payload.get("hook_event_name") == "SessionStart":
                if payload.get("source") in ("startup", "clear"):
                    self._file.unlink(missing_ok=True)
            if self._file and self._file.is_file():
                for entry in read_lines(self._file):
                    if isinstance(entry, list):
                        self._known = entry
                    elif "message" in entry:
                        self._now, self._before = entry["message"], self._now or self._before
                    elif "at" in entry:
                        self._now.append(entry["at"])
                    elif "had" in entry:
                        self.had = entry["had"]
                    elif "uncompacted" in entry:
                        self.uncompacted = entry["uncompacted"]
                self._file.touch()  # it is in use, however old the session is
        except OSError:
            self._file = None  # nothing can be kept, and each project says so in its own way
        found = [settings] if settings else self._find()
        # One that is gone took its verifier with it, which the person has to know.
        self.lost = [Path(each) for each in self.had if Path(each) not in found or not os.path.exists(each)]
        self.projects = [place for place in found if place not in self.lost]

    def _keep(self, entry: list | dict) -> None:
        if self._file:
            try:
                add_lines(self._file, entry)
            except OSError:
                self._file = None

    def _find(self) -> list[Path]:
        folder = self.folder
        own = [folder] if _uses_prompteng(folder, above=True) else []
        if own and self._known is None:
            self._known = _OWN
            self._keep(self._known)
        if self._known == _OWN:
            return own
        if folder == Path.home().resolve():
            return own  # not a place for one session's repositories, and some systems guard what is in it
        if not os.access(folder, os.R_OK | os.X_OK):
            return own  # removed since the session began, or closed to us
        below = (child for child in sorted(folder.iterdir()) if os.access(child, os.R_OK | os.X_OK) and child.is_dir())
        found = [child for child in below if _uses_prompteng(child)]
        if self._known is None:
            if not self._file:
                return found
            self._known = [place.name for place in found]
            self._keep(self._known)
        taken: set[Path] = set()  # prompts below that the folder's own settings bring in already
        if own:
            with suppress(ConfigError, OSError, RuntimeError):  # it says so when it answers
                taken = {library.resolve() for library in find(folder).libraries}
        return own + [
            place
            for place in found
            if (place.name in self._known or place.resolve() in _approved())
            and not _only_prompts_of(place, taken)
        ]

    def _below(self) -> list[Path]:
        """The projects without the folder that holds them, as whatever the agent does there is inside that one."""
        return [place for place in self.projects if place != self.folder]

    def at_work(self) -> list[str]:
        """The names of the projects below the folder that the agent works in, as far as that is known."""
        there = {place.name for place in self._below()}  # the agent can have removed one since
        return [name for name in self._now if name in there] or [name for name in self._before if name in there]

    def message(self, named: Iterable[str]) -> None:
        self._keep({"message": list(named)})

    def keep_verifiers(self, had: dict[str, str]) -> None:
        if had != self.had:
            self._keep({"had": had})

    def keep_uncompacted(self, opened: Iterable[str], compacted: bool) -> None:
        """Remember which projects have not been told that the agent has only a summary of what they gave it."""
        every = [self._settings or self.folder, *(self.folder / name for name in self._known or ()), *self.projects]
        left = {*self.uncompacted, *(str(place) for place in every if compacted)}.difference(opened)
        if left != set(self.uncompacted):
            self._keep({"uncompacted": sorted(left)})

    def _ways(self, place: Path) -> set[str]:
        """How a path can name a project's folder: as the session's folder was given, and with its links followed."""
        return {str(way).lower() for way in (self.folder / place.name, self._given / place.name, place.resolve())}

    def works_in(self, payload: dict) -> list[str]:
        """The names of those that a tool was just used in: that it was given the name of, or the folder it ran in."""
        folder = Path(payload.get("cwd") or self.folder)
        paths: set[str] = set()
        for name, text in islice(_texts("", payload.get("tool_input")), _FIELDS):
            # A text of several lines is also most likely what a file is to hold, unless it is a command.
            if name == "command" or len(text) <= _LONGEST_PATH and "\n" not in text:
                paths |= _paths(text[:_LOOKED_AT], folder)
        names = []
        for place in self._below():
            ways = self._ways(place)
            inside = tuple(way + os.sep for way in ways)
            if folder.resolve().is_relative_to(place.resolve()) or any(
                path in ways or path.startswith(inside) for path in paths
            ):
                names.append(place.name)
        for name in names:
            if name not in self._now:
                self._keep({"at": name})
        return names
