"""The command line: split, list, show, prepend, verify, and the two ways in for agents."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from contextlib import suppress
from dataclasses import asdict, replace
from pathlib import Path

from . import __doc__ as about
from . import config as settings
from .choose import divide, prepend, render
from .context import Context, ContextError, describe, from_pairs
from .library import LibraryError, Prompt, by_id, is_prompt, load, load_file, missing
from .session import Session, session_here
from .split import SIZE, apply, front_matter, plan, split_text, to_lines


def _split(args: argparse.Namespace, config: settings.Config) -> int:
    held = _sources(config, whole=not args.file)
    if args.file:
        path = Path(args.file).resolve()
        source = Path(os.path.relpath(path, config.root)).as_posix()
        name = args.name or re.sub(r"[\W_]+", "-", path.stem.lower()).strip("-")
        if not re.fullmatch(r"[\w-]+", name):
            raise LibraryError(f"{name!r} cannot name a folder; pass --name with letters, digits and hyphens")
        # A file that was moved keeps the size that it was split with at its old place.
        gone = (size for (folder, old), size in held.items() if folder == name and not (config.root / old).is_file())
        return _split_one(args, config, held, name, source, args.max or held.get((name, source)) or next(gone, SIZE))
    if args.name or args.max or args.always:
        raise LibraryError("--name, --max and --always are for one file, so name it")
    if not held:
        print(f"no prompts in {config.library}, so there is nothing to split again")
        return int(args.check)  # they were deleted, or the settings name another folder
    return max([_split_one(args, config, held, *each, size) for each, size in held.items()], default=0)


Sources = dict[tuple[str, str], int]


def _sources(config: settings.Config, whole: bool) -> Sources:
    """What was split into the project's own folder: each name and file, and the size of its prompts.

    A damaged prompt is a fault only where the `whole` folder is asked for. It may be of another source.
    """
    found: Sources = {}
    for path in sorted(config.library.rglob("*.md")):
        with suppress(*() if whole else (LibraryError,)):
            if is_prompt(path):
                prompt, _ = load_file(path)
                found[prompt.id.split("/", 1)[0], prompt.source] = prompt.max or SIZE
    return found


def _split_one(
    args: argparse.Namespace, config: settings.Config, held: Sources, name: str, source: str, size: int
) -> int:
    path = config.root / source
    if not path.is_file():
        raise LibraryError(f"{source}: no such file. If it is gone for good, delete {config.library / name}")
    text = path.read_text(encoding="utf-8-sig")
    prompts = split_text(text, name, source, size, config.contexts)
    if not prompts:
        raise LibraryError(f"{source} has no instructions to split")
    others = [(folder, other) for folder, other in held if other != source]
    for folder, other in others:
        # The prompts of a file that was moved pass to the new one, with the settings made in them.
        if folder == name and (config.root / other).is_file() and not args.force:
            raise LibraryError(f"{config.library / name} already holds {other}; pass --name to keep {source} apart")
    changes = plan(prompts, config.library / name, args.always)
    ids = {prompt.id for prompt in changes.prompts}
    moved = {prompt.id: prompt.path for prompt in changes.remove if prompt.id in ids}
    for prompt in changes.stray:
        print(f"note: {prompt.path} is {prompt.id}, which is not in {source}. If it was split from there, delete it")
    if args.check:
        for prompt in changes.write:
            print(f"in the wrong place: {moved[prompt.id]}" if prompt.id in moved else f"out of date: {prompt.id}")
        for prompt in changes.remove:
            if prompt.id not in moved:
                print(f"no longer in {source}: {prompt.id}")
        return int(bool(changes.write or changes.remove))
    if changes.edited and not args.force:
        names = ", ".join(prompt.id for prompt in changes.edited)
        raise LibraryError(f"edited by hand since the last split: {names}. Move the edits to {source}, or pass --force")
    apply(changes)
    print(
        f"{source}: {len(prompts)} prompts in {config.library / name} "
        f"({len(changes.write)} written, {len(changes.remove)} removed)"
    )
    for path_before in moved.values():
        print(f"note: {path_before} was in the wrong place and is moved back")
    for folder, other in others:
        if folder != name and not (config.root / other).is_file():
            print(f"note: {other} is gone, but its prompts are still in use. If it was moved, delete {config.library / folder}")
    if skipped := front_matter(to_lines(text)):
        print(f"note: lines 1-{skipped} are the file's own settings and were left out")
    for prompt, now in changes.dropped:
        said, says = _settings(prompt) or "nothing", _settings(now) or "nothing" if now else "its text is gone"
        print(f"note: what was set by hand in {prompt.id} is not kept: {said}. Now: {says}")
    for prompt in prompts:
        if len(prompt.body) > size:
            print(f"note: {prompt.id} is one block of {len(prompt.body)} characters and was kept whole")
    return 0


def _settings(prompt: Prompt) -> str:
    said = [describe(prompt.where)] * bool(prompt.where) + ["always"] * prompt.always
    said += [f"{name}={getattr(prompt, name)}" for name in ("kind", "rule") if getattr(prompt, name)]
    return " ".join(said + [f'{name}="{each}"' for name in ("when", "like") for each in getattr(prompt, name)])


def _list(args: argparse.Namespace, config: settings.Config) -> int:
    prompts = load(*config.libraries)
    for path in sorted(config.library.rglob("*.md")):
        if not is_prompt(path):
            print(f"note: {path} has no front matter, so it is not a prompt", file=sys.stderr)
    if gap := missing(*config.libraries):
        print(gap, file=sys.stderr)
    if args.json:
        shown = [{"id": p.id, "title": p.title, "always": p.always, "when": p.when, **p.purpose} for p in prompts]
        print(json.dumps(shown, ensure_ascii=False))
    else:
        for prompt in prompts:
            said = _settings(replace(prompt, like=()))  # an agent can run this too, and those would tell it nothing
            print(f"{prompt.id}\t{said}\t{prompt.title}")
    return 0


def _changes(args: argparse.Namespace, config: settings.Config) -> Context:
    pairs: dict[str, str] = {}
    for pair in args.context:
        name, equals, value = pair.partition("=")
        if not equals:
            raise ContextError(f"-c {pair}: write NAME=VALUE, or {pair}= to end it")
        pairs[name] = f"{pairs[name]},{value}" if name in pairs else value
    return from_pairs(pairs, config.contexts)


def _show(args: argparse.Namespace, config: settings.Config) -> int:
    if args.here and not session_here():
        raise LibraryError("no agent told this command its session, so name it with --session instead of --here")
    name = session_here() if args.here else args.session
    if args.context:
        if args.id:
            raise LibraryError("give ids, or a context with -c, and not both")
        session = Session(config, name)
        chosen = session.catch_up(context=_changes(args, config))
        session.accept(chosen, message=False)
        if chosen.warning:
            print(chosen.warning, file=sys.stderr)
        print(render(chosen) or "Nothing more applies in this context.")
        return 0
    if not args.id:
        raise LibraryError("name a prompt, or a context with -c")
    prompts = by_id(load(*config.libraries), args.id)
    if name:
        Session(config, name).give(prompts[each] for each in args.id)
    print("\n\n".join(prompts[each].body for each in args.id))
    return 0


def _prepend(args: argparse.Namespace, config: settings.Config) -> int:
    message = sys.stdin.read() if args.message == "-" else args.message
    session, changes = Session(config, args.session), _changes(args, config)
    chosen, decision = session.before_response(message, use=args.use, context=changes, start=args.start)
    warning = " ".join(filter(None, [chosen.warning, missing(*config.libraries)]))
    if args.json:
        answer = {
            "text": prepend(chosen, message),
            "parts": asdict(divide(chosen, message)),
            "prompts": [{"id": choice.prompt.id, "why": choice.why} for choice in chosen.used],
            "left_out": [choice.prompt.id for choice in chosen.left_out],
            "given_before": [choice.prompt.id for choice in chosen.before],
            "ended": list(chosen.ended),
            "context": chosen.context,
            "warning": warning,
        }
        print(json.dumps(answer | decision.as_dict(), ensure_ascii=False))
    else:
        if warning:
            print(warning, file=sys.stderr)
        if decision.action != "allow" or decision.note:
            print(decision.explain(), file=sys.stderr)
        if decision.action != "deny":
            print(prepend(chosen, message))
    return int(decision.action in ("ask", "deny"))


def _verify(args: argparse.Namespace, config: settings.Config) -> int:
    session, text = Session(config, args.session), sys.stdin.read()
    if args.event == "after-response":
        decision = session.after_response(text)
    else:
        try:
            action = json.loads(text)
            tool, arguments = action["tool"], action["input"]
        except (ValueError, KeyError, TypeError) as error:
            raise LibraryError('give the action as JSON: {"tool": "...", "input": {...}}') from error
        if args.event == "before-action":
            decision = session.before_action(tool, arguments)
        else:
            decision = session.after_action(tool, arguments, action.get("output"), bool(action.get("failed")))
    print(json.dumps(decision.as_dict(), ensure_ascii=False))
    return int(decision.action in ("ask", "deny"))


def _hook(settings_file: Path | None, agent: str) -> int:
    from .agents import AGENTS, answer

    if agent and agent not in AGENTS:
        print(f"prompteng: unknown agent {agent!r}. Known: {', '.join(AGENTS)}", file=sys.stderr)
        return 1  # as 2 holds the step back in many agents
    # Bytes in and ASCII out, so that no system's own encoding can get in the way.
    if reply := answer(sys.stdin.buffer.read().decode("utf-8", "replace"), settings_file, agent):
        print(json.dumps(reply))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="prompteng", description=about)
    parser.add_argument("--config", type=Path, help="prompteng.toml or project folder, instead of the nearest upwards")
    commands = parser.add_subparsers(dest="command", required=True)

    split = commands.add_parser("split", help="break an instruction file into prompts, or bring them up to date")
    split.add_argument("file", nargs="?", help="without it, every file that was split before")
    split.add_argument("--name", help="folder and start of each id (default: the file's name)")
    split.add_argument("--max", type=int, help=f"characters a prompt should stay under (default: as before, or {SIZE})")
    split.add_argument("--always", metavar="REGEX", help="mark prompts whose title matches to go with every message")
    split.add_argument("--check", action="store_true", help="change nothing; exit 1 when the prompts are out of date")
    split.add_argument("--force", action="store_true", help="replace prompts that were edited by hand")

    listing = commands.add_parser("list", help="every prompt's id and title")
    listing.add_argument("--json", action="store_true")

    show = commands.add_parser("show", help="the text of some prompts")
    show.add_argument("id", nargs="*")
    whose = show.add_mutually_exclusive_group()
    whose.add_argument("--session", default="", help="count these prompts as given to the agent in this session")
    whose.add_argument("--here", action="store_true", help="the same, for the agent's session that this runs in")

    front = commands.add_parser("prepend", help="put the prompts that apply in front of a message, and verify it")
    front.add_argument("message", nargs="?", default="-", help="the message, or - to read standard input")
    front.add_argument(
        "--use", action="append", metavar="ID", help="choose this prompt instead of finding them by words; repeatable"
    )
    front.add_argument("--session", default="", help="remember what the agent was given, for later calls")
    for command, what in (show, "show what applies there, and"), (front, "choose by it, and"):
        command.add_argument(
            "-c",
            "--context",
            action="append",
            default=[],
            metavar="NAME=VALUE",
            help=f"what changes in the context, such as stage=release: {what} stay in it; repeatable, and empty ends it",
        )
    front.add_argument("--start", action="store_true", help="begin the session anew, with no prompt in force")
    front.add_argument("--json", action="store_true")

    verify = commands.add_parser("verify", help="check a response or an action, read from standard input")
    verify.add_argument("event", choices=["before-action", "after-action", "after-response"])
    verify.add_argument("--session", default="")

    hook = commands.add_parser("hook", help="answer an event of an agent's session, read from standard input as JSON")
    hook.add_argument("--agent", default="", help="which agent it is, if that can't be seen, or `plain` for your own")
    commands.add_parser("mcp", help="serve the tool over the Model Context Protocol")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "hook":
        return _hook(args.config, args.agent)
    try:
        if args.config:
            config = settings.named(args.config)
        else:
            config = settings.find(Path.cwd())
        if args.command == "mcp":
            try:
                from .mcp_server import build
            except ModuleNotFoundError:
                print("prompteng mcp needs the SDK: pip install 'prompteng[mcp]'", file=sys.stderr)
                return 2
            build(config).run()
            return 0
        run = {"split": _split, "list": _list, "show": _show, "prepend": _prepend, "verify": _verify}
        return run[args.command](args, config)
    except (ContextError, LibraryError, settings.ConfigError, OSError, UnicodeError, re.error) as error:
        print(f"prompteng: {error}", file=sys.stderr)
        return 2
