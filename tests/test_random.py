"""Random guides, sessions and budgets, each with what has to be true of it.

A fault in the splitter or in a session often needs a combination that nobody thinks of when writing a test. A seed
always makes the same case, so a fault comes with its seed. The tests try a few, in seconds. After a change to split.py,
choose.py or session.py try many more: `python tests/test_random.py FROM TO` prints the faults.
"""

import os
import random
import re
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import pytest

from prompteng.choose import choose, render
from prompteng.config import find
from prompteng.context import fits
from prompteng.library import Prompt, dump
from prompteng.session import Session
from prompteng.split import split_text

# --- Guides: every line that stands under "Never" keeps that word, and no other line gets it.

FORBIDS = """**Never** run this:|Never do these:|**Never do these:**|You must not use *these*:|**Do not** try these:
__Never__ do any of these:|**Never**|**Don't**|**Must not:**|Never|❌ **Never**|**Never do these**|**DO NOT**
**Never** do these|**Never** do any of the following.|**DO NOT** edit these files|**Never** run this.
Never do any of these.|**Do not** touch it.""".replace("\n", "|").split("|")
ORDERS = "**Always**|**Always** do these:|**Do these:**|Do these:|**Please do all of these:**|Always".split("|")
INSTEAD = "Always do these:|Do these:|You must do these:|Instead, run these:|Always|Please do all of these:".split("|")
# What ends a "Never" only where that is plain text, as a bold one reaches to the next label or heading.
ENDS_PLAIN = """Allowed:|When you deploy, always do these:|Before each release, run:|For a release, use these:|Run:
Then run these:|Use the first one:|Deploy:|Steps:|The tests:|Before each release run:|Before a release run these files:
On a server:|Follow these steps, in order:|Before each release complete these steps:
On a server use only these commands:""".replace("\n", "|").split("|")
COMMENTS = ("<!-- from the incident -->", "<!-- first\nsecond line\n\nthird -->", "<!--\nnote\n-->")
FORBIDDING = re.compile(r"\b(never|not|don't)\b", re.IGNORECASE)


class Guide:
    """Blocks of Markdown with numbered lines, `w1w` and so on.

    `forbidden` says of each whether it is forbidden. A line that a reader could take either way is not in it.
    """

    def __init__(self, seed: int) -> None:
        self.random = random.Random(seed)
        self.blocks: list[str] = []
        self.forbidden: dict[str, bool] = {}
        self.lines = 0
        if self.random.random() < 0.5:
            self.blocks.append("# Rules")
        for _ in range(self.random.randint(1, 6)):
            kind = self.random.choice(["text", "text", "never", "code", "list", "label", "heading", "order"])
            getattr(self, f"add_{kind}")()

    def line(self, forbidden: bool | None = False) -> str:
        self.lines += 1
        name = f"w{self.lines}w"
        if forbidden is not None:
            self.forbidden[name] = forbidden
        words = [self.random.choice(["alpha", "beta", "gamma", "delta"]) for _ in range(self.random.randint(1, 12))]
        return f"{name} {' '.join(words)}"

    def code(self, forbidden: bool | None = False, indent: str = "") -> str:
        return f"{indent}```\n{indent}{self.line(forbidden)}\n{indent}```"

    def items(self, forbidden: bool | None = False, most: int = 5, mark: str = "- ") -> str:
        return "\n".join(mark + self.line(forbidden) for _ in range(self.random.randint(1, most)))

    def add_text(self) -> None:
        self.blocks.append(f"{self.line()}.")

    def add_heading(self) -> None:
        self.blocks.append(f"{'#' * self.random.randint(1, 3)} {self.random.choice(['Rules', 'Testing', 'Style'])}")

    def add_code(self) -> None:
        self.blocks.append(self.code())

    def add_list(self) -> None:
        self.blocks += [f"{self.line()}.", self.items(most=4)]

    def add_label(self) -> None:
        self.blocks.append(f"**{self.random.choice(['Testing', 'Release'])}.** {self.line()}.")

    def add_order(self) -> None:
        self.blocks.append(self.random.choice(ORDERS))
        under = self.random.choice(["code", "list", "text", "label"])
        if under == "code":
            self.blocks.append(self.code())
        elif under == "list":
            self.blocks.append(self.items())
        elif under == "text":
            self.blocks.append(f"{self.line()}.")
        else:
            self.blocks += [f"**Tests.** {self.line()}", "# Other"]

    def add_instead(self, more: bool) -> str:
        """Now and then what to do instead, which ends the "Never" above it."""
        if self.random.random() < 0.5:
            return "nothing"
        under = self.random.choice(["list", "list", "code", "labels", "headings"])
        self.blocks.append(self.random.choice(INSTEAD + ENDS_PLAIN if more else INSTEAD))
        if self.random.random() < 0.3 and under != "code":
            self.blocks.append(self.random.choice(["For a release:", "On a laptop:"]))
        if under == "list":
            self.blocks.append(self.items(most=4))
        elif under == "code":
            self.blocks.append(self.code())
        else:
            for number in range(self.random.randint(1, 3)):
                if under == "labels":
                    self.blocks.append(f"**Test {number}.** {self.line()}")
                else:
                    self.blocks += [f"#### Test {number}", self.line()]
        return under

    def add_never(self) -> None:
        words = self.random.choice(FORBIDS)
        bold = bool(re.fullmatch(r"\*\*[^*]*\*\*", words))  # all of it, so it is the title of what follows
        label = words.startswith(("**", "__"))
        whole = words == "**Do not** touch it."  # says all by itself, so only what stands right under it is clear
        self.blocks.append(words)
        if self.random.random() < 0.3 and not whole:
            self.blocks.append(self.random.choice(["In production:", "On a *server*:"]))
        under = ["code", "codes", "list", "loose", "mixed", "nested"]
        if not whole:
            under += ["labels", "headings", "code in items", "text", "tight", "groups", "deep", "deep"]
        kind = self.random.choice(under)
        parts = kind in ("labels", "headings")
        # Without a colon, only what stands in a label's own part is sure to be forbidden.
        sure = True if not parts and (words.rstrip("*_").endswith(":") or label) else None
        plain = not label and not bold
        if parts:
            self.add_parts(kind, sure, plain)
        elif kind == "tight":
            self.blocks[-1] += f"\n{self.items(sure)}"
        elif kind == "text":
            self.blocks += [f"{self.line(sure)}." for _ in range(self.random.randint(1, 3) if bold else 1)]
        elif kind == "groups":
            for number in range(self.random.randint(1, 3)):
                self.blocks += [f"In place {number}:", self.items(sure if number == 0 or label else None, most=3)]
        else:
            self.add_things(kind, sure)
        if label:
            self.blocks.append("# Other")
        if kind != "text" or bold:
            self.add_instead(plain or parts)
        if bold or kind == "text" and label:
            self.blocks.append("# Other")
        self.blocks.append(f"{self.line()}.")

    def add_parts(self, kind: str, sure: bool | None, plain: bool) -> None:
        """Labels or headings under a "Never"."""
        for _ in range(self.random.randint(1, 4)):
            name = self.random.choice(["Drop", "Delete", "Print"])
            if kind == "labels":
                self.blocks.append(f"**{name}.** {self.line(sure)}")
            else:
                self.blocks += [f"#### {name}", self.line(sure)]
            if self.random.random() < 0.4:
                self.blocks.append(f"{self.line(sure)}.")
        if self.add_instead(True) in ("list", "code") and kind == "headings":
            self.blocks += ["#### Lose", self.line()]
            self.add_instead(True)
        self.blocks.append("# Other")

    def add_things(self, kind: str, sure: bool | None) -> None:
        """Code and lists of all kinds under a "Never"."""
        many = range(self.random.randint(1, 4))
        if kind == "code":
            self.blocks.append(self.code(sure))
        elif kind == "codes":
            self.blocks += [self.code(sure) for _ in range(self.random.randint(2, 3))]
        elif kind == "list":
            self.blocks.append(self.items(sure, mark=self.random.choice(["- ", "- ", "  - ", "1. ", "* ", " 2) "])))
        elif kind == "loose":
            self.blocks += [f"- {self.line(sure)}" for _ in many]
        elif kind == "mixed":
            self.blocks += [f"- {self.line(sure)}", "```\ncode\n```", f"- {self.line(sure)}"]
        elif kind == "nested":
            self.blocks.append("\n".join(f"- {self.line(sure)}\n  - {self.line(sure)}" for _ in many))
        elif kind == "code in items":
            self.blocks.append("\n".join(f"- {self.line(sure)}\n\n{self.code(sure, '  ')}" for _ in many))
        else:
            self.blocks += ["\n\n".join(self.deep_item(sure)) for _ in range(self.random.randint(1, 3))]

    def deep_item(self, sure: bool | None) -> list[str]:
        """The paragraphs, lists and code of one item."""
        parts = [f"- {self.line(sure)}"]
        for _ in range(self.random.randint(1, 4)):
            inside = self.random.choice(["text", "text", "list", "list", "code", "led"])
            if inside == "text":
                parts.append(f"  {self.line(sure)}.")
            elif inside == "list":
                parts.append(self.items(sure, most=3, mark="  - "))
            elif inside == "code":
                parts.append(self.code(sure, "  "))
            else:
                pairs = [f"  - {self.line(sure)}\n\n    {self.line(sure)}." for _ in range(self.random.randint(1, 2))]
                parts += ["  In a pinch:", "\n".join(pairs)]
        return parts

    def text(self) -> str:
        """The blocks as a file, with comments, with blank lines left out and with lines wrapped."""
        comments, close = self.random.choice([0, 0.3, 0.6]), self.random.choice([0, 0, 0.5, 1])
        text = self.blocks[0]
        for above, below in zip(self.blocks, self.blocks[1:], strict=False):
            apart = stays_apart(above, below)
            if apart and self.random.random() < close:
                text += f"\n{below}"
                continue
            gap = "\n\n"
            while self.random.random() < comments:
                gap += self.random.choice(COMMENTS) + self.random.choice(["\n\n", "\n"])
            if below.startswith(("**", "__")):  # it is a label only after a blank line
                gap = gap if gap.endswith("\n\n") else f"{gap}\n"
            elif close and len(gap) > 2 and self.random.random() < 0.5 and (gap.endswith("\n\n") or apart):
                gap = gap[1:]
            text += gap + below
        if self.random.random() < 0.2:
            text = f"{self.random.choice(COMMENTS)}\n\n{text}"
        return text if self.random.random() < 0.4 else self.wrapped(text)

    def wrapped(self, text: str) -> str:
        """The same, where some items and introductions go on in the next line, which is indented in any way."""
        lines, code = [], False
        for line in text.split("\n"):
            code = code != line.lstrip().startswith("```")
            item = re.match(r"( *)([-*] |\d+[.)] )?(?:\*\*\w+\.\*\* )?w\d+w(?= \w)", line)
            begun = item or re.match(r"(?:Never|Do not|You must not|Before each|On a)(?= \w+ )", line)
            if begun and not code and self.random.random() < 0.4:
                indents = [0, 2]
                if item and item[2] or self.random.random() < 0.3:
                    before = len(item[1]) if item else 0
                    indents = [0, 0, 1, before, before + 2, before + 4]
                line = f"{begun[0]}\n{' ' * self.random.choice(indents)}{line[begun.end() + 1 :]}"
            lines.append(line)
        return "\n".join(lines)


def stays_apart(above: str, below: str) -> bool:
    """Whether Markdown keeps two blocks apart with no blank line between them."""
    last, first = above.split("\n")[-1], below.split("\n")[0]
    item = re.compile(r" *([-*]|\d[.)]) ")
    if first.startswith(("```", "#")):
        return True
    if first.startswith(("**", "__")) or last.startswith(" "):
        return False
    return last.startswith(("```", "#")) or bool(item.match(first)) and not item.match(last)


def faults_in_guide(seed: int) -> list[str]:
    guide = Guide(seed)
    text, faults = guide.text(), []
    for limit in (60, 120, 250, 600, 2000):
        prompts = split_text(text, "x", "x.md", limit)
        for name, forbidden in guide.forbidden.items():
            (prompt,) = [each for each in prompts if name in each.body]
            title, above = (re.sub(r"[_*]", " ", part) for part in (prompt.title, prompt.body.split(name)[0]))
            if forbidden and not FORBIDDING.search(title) and not FORBIDDING.search(above):
                faults.append(f"guide {seed}, limit {limit}: {name} lost its prohibition, in {prompt.title!r}")
            if not forbidden and FORBIDDING.search(title):
                faults.append(f"guide {seed}, limit {limit}: {name} got one, in {prompt.title!r}")
    return faults


# --- Budgets: what is chosen fits, and no prompt is named twice.


def faults_in_choice(seed: int) -> list[str]:
    pick = random.Random(seed)
    builder = ("role", ("builder",))
    prompts = [
        Prompt(
            f"x/{'n' * pick.choice((1, 5, 60, 200))}{number}",
            f"Deploy {number}",
            "x.md",
            (number, number),
            "Deploy it. " * pick.choice((1, 20, 60, 150, 400)),
            when=pick.choice([(), (), ("ship it",)]),
            always=pick.random() < 0.35,
            where=pick.choice([(), (), (builder,), (("stage", ("2", "3")), builder)]),
            kind=pick.choice(["", "guardrail"]),
        )
        for number in range(pick.choice((1, 2, 4, 8, 20)))
    ]
    ids, limit = [prompt.id for prompt in prompts], pick.choice((1, 3, 5))
    contexts = [{}, {"role": ("builder",)}, {"stage": ("2",), "role": ("builder",)}, {"stage": ("9",)}]
    more: dict = {"limit": limit, "context": pick.choice(contexts)}
    if pick.random() < 0.3:
        more["given"] = {name: pick.random() < 0.5 for name in ids if pick.random() < 0.4}
    if pick.random() < 0.2:
        more["ended"] = [f"y/{'e' * pick.choice((3, 90))}{number}" for number in range(pick.choice((1, 5)))]
    if pick.random() < 0.3:
        more["earlier"] = [name for name in ids if pick.random() < 0.4]
    asked = [name for name in ids if pick.random() < 0.3] if pick.random() < 0.25 else []
    message, faults = pick.choice(["deploy", "ship it", "hi", "deploy and ship it"]), []
    for budget in range(200, 6000, pick.choice((70, 130, 400))):
        chosen = choose(prompts, message, budget=budget, **more, **({"use": asked} if asked else {}))
        size = len(render(chosen))
        if not asked and size > budget and (chosen.used or chosen.named):  # what was asked for comes whatever its size
            faults.append(f"choice {seed}: {size} characters in a budget of {budget}")
        named = [choice.prompt.id for choice in (*chosen.used, *chosen.left_out, *chosen.before)]
        if len(named) != len(set(named)):
            faults.append(f"choice {seed}: a prompt is named twice in a budget of {budget}")
        if sum(not choice.must for choice in chosen.used if choice.prompt.id not in asked) > limit:
            faults.append(f"choice {seed}: more than {limit} prompts in a budget of {budget}")
    return faults


# --- Sessions: what the session believes is what the agent has, also when prompts change and messages get lost.

VALUES = {"stage": ["1", "1.2", "1.2.3", "2"], "role": ["a", "b", "c"], "task": ["t", "u"], "situation": ["x", "y"]}
LABELS = {"stage": "S", "role": "R", "task": "T", "situation": "X"}
CONTEXT = """[context]
stage = "S"
role = "R"
task = {label = "T", within = "stage"}
situation = {label = "X", within = ["stage", "role", "task"]}
"""


class Conversation:
    """Messages in one session, and what is true of the agent whatever the session believes."""

    def __init__(self, seed: int, root: Path) -> None:
        self.random, self.root, self.name = random.Random(seed), root, f"s{seed}"
        self.has: dict[str, str] = {}  # the texts in front of the agent
        self.follows: set[str] = set()  # what it was told applies
        self.excused: set[str] = set()  # can be in force without its knowledge, which the guide allows
        self.unsure: set[str] = set()  # what the last message brought, if that may not have arrived
        self.prompts: dict[str, Prompt] = {}
        self.faults: list[str] = []
        self.step = 0
        budget, limit = self.random.choice([1000, 1000, 1500, 8000]), self.random.choice([0, 2, 5])
        (root / "prompts").mkdir(parents=True)
        (root / "prompteng.toml").write_text(f"budget = {budget}\nlimit = {limit}\n{CONTEXT}")
        for number in range(self.random.randrange(3, 14)):
            self.write(number)

    def write(self, number: int) -> None:
        """Write a prompt, or another text and other settings for one that is there."""
        pick = self.random
        body = f"## Title {number}\n\nVersion {self.step} {pick.choice(['apple', 'pear', 'plum'])}"
        self.prompts[f"g/{number}"] = prompt = Prompt(
            f"g/{number}",
            f"Title {number}",
            "g.md",
            (number + 1, number + 1),
            body + " word" * pick.randrange(5, pick.choice([120, 120, 300])),
            when=(pick.choice(["ship it", "go live"]),) if pick.random() < 0.3 else (),
            always=pick.random() < 0.15,
            where=tuple(
                (name, tuple(pick.sample(values, pick.choice([1, 1, 2]))))
                for name, values in VALUES.items()
                if pick.random() < 0.35
            ),
        )
        (self.root / "prompts" / f"{number}.md").write_text(dump(prompt))

    def session(self) -> Session:
        """The session as each command and each hook finds it, from its file."""
        return Session(find(self.root), self.name)

    def go_on(self) -> None:
        self.step += 1
        what = self.random.random()
        if what < 0.12:
            number = self.random.randrange(len(self.prompts))
            self.write(number)
            self.excused |= {f"g/{number}"} & self.unsure
        elif what > 0.92:
            self.session().compacted()
            self.has = {}
        lines = [
            f"{label}: {self.random.choice([*VALUES[name], ''])}\n"
            for name, label in LABELS.items()
            if self.random.random() < 0.3
        ]
        text = self.random.choice(["hello", "ship it now", "go live", "apple pear", "plum and apple", "title 3"])
        self.message("".join(lines) + f"\n{text}")

    def message(self, message: str) -> None:
        session = self.session()
        asked = [self.random.choice([*self.prompts])] if self.random.random() < 0.1 else []
        chosen = session.choose(message, use=asked or None)
        block, was = render(chosen), {entry["id"] for entry in session.in_force}
        used, before, left_out = (
            {choice.prompt.id for choice in choices} for choices in (chosen.used, chosen.before, chosen.left_out)
        )
        ended = set(chosen.ended)
        must = {name for name, each in self.prompts.items() if self.applies(each, chosen.context)}
        self.check(not must - used - before - left_out, "a prompt applies here and is nowhere")
        self.check(all(self.prompts[name].body in block for name in used), "a prompt came without its text")
        self.check(all(self.has.get(name) == self.prompts[name].body for name in before), "it never got what it has")
        self.check(not must & left_out or "did not fit: g/" in block, "what was left out is not said")
        self.check(not ended & (used | before), "a prompt has ended and applies")
        self.check(len(ended) == len(chosen.ended), "a prompt ended twice")
        self.check(bool(asked) or len(block) <= session.config.budget, "over the budget")

        fate = self.random.choice(["sure", "arrives", "arrives", "interrupted", "lost"])
        session.accept(chosen, sure=fate == "sure")
        force = {entry["id"] for entry in session.in_force}
        if fate == "lost":
            by_words = {choice.prompt.id for choice in (*chosen.used, *chosen.before) if not choice.must}
            self.excused |= by_words
        else:
            told_again = set(chosen.again)
            self.check(before - told_again <= self.follows, "it is said to apply still, and was said to have ended")
            self.has |= {name: self.prompts[name].body for name in used}
            self.follows = (self.follows | used | before & told_again) - ended
            if fate == "arrives":
                self.session().arrived()
            self.excused |= left_out
            self.check(self.follows <= force, "the agent holds to what has ended")
            self.check(force <= self.follows | self.excused, "the verifier holds it to what it was not told")
        self.unsure |= used | before
        if fate not in ("lost", "interrupted"):
            self.unsure = set()
        self.check(force == {entry["id"] for entry in self.session().in_force}, "the session's file differs")
        self.check(used | before <= force, "a prompt applies and is not in force")
        self.check(was - force <= ended, "a prompt ended and that is not said")
        self.check(not ended & force, "a prompt has ended and is in force")

    @staticmethod
    def applies(prompt: Prompt, context: dict) -> bool:
        fit = fits(prompt.where, context)
        return fit is not False and (prompt.always or bool(prompt.where and fit))

    def check(self, holds: bool, fault: str) -> None:
        if not holds:
            self.faults.append(f"session {self.name[1:]}, message {self.step}: {fault}")


def faults_in_session(seed: int, folder: Path) -> list[str]:
    conversation = Conversation(seed, folder / str(seed))
    for _ in range(24):
        conversation.go_on()
    return conversation.faults


def test_a_forbidden_line_keeps_its_prohibition_and_no_other_line_gets_one():
    assert not [fault for seed in range(1500) for fault in faults_in_guide(seed)]


def test_what_is_chosen_fits_the_budget_and_comes_once():
    assert not [fault for seed in range(100) for fault in faults_in_choice(seed)]


@pytest.fixture
def sessions(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return lambda: [fault for seed in range(40) for fault in faults_in_session(seed, tmp_path)]


def test_a_session_knows_what_the_agent_has(sessions):
    assert not sessions()


@pytest.mark.parametrize("title, fault", [("Rules", "lost its prohibition"), ("Never do these", "got one")])
def test_a_title_that_is_wrong_is_found(monkeypatch, title, fault):
    def broken(*given, split=split_text):
        return [replace(prompt, title=title) for prompt in split(*given)]

    monkeypatch.setitem(globals(), "split_text", broken)
    assert any(fault in found for seed in range(20) for found in faults_in_guide(seed))


@pytest.mark.parametrize(
    "setting, more, fault", [("budget", 300, "characters in a budget"), ("limit", 1, "more than"), ("used", 0, "twice")]
)
def test_a_choice_that_is_wrong_is_found(monkeypatch, setting, more, fault):
    def broken(*given, choose=choose, **settings):
        if setting in settings:
            return choose(*given, **settings | {setting: settings[setting] + more})
        chosen = choose(*given, **settings)
        return replace(chosen, before=(*chosen.before, *chosen.used))

    monkeypatch.setitem(globals(), "choose", broken)
    assert any(fault in found for seed in range(20) for found in faults_in_choice(seed))


@pytest.mark.parametrize(
    "name, broken, fault",
    [
        ("_quiet", property(lambda now: set(), lambda now, _: None), "was said to have ended"),
        ("_forget_texts", lambda now: None, "it never got what it has"),
        ("_applying", lambda now, _: now.in_force, "the verifier holds it to what it was not told"),
    ],
)
def test_a_session_that_is_wrong_is_found(sessions, monkeypatch, name, broken, fault):
    monkeypatch.setattr(Session, name, broken, raising=False)
    assert any(fault in found for found in sessions())


def try_all(seeds: range) -> int:
    """Print every fault, and say as the exit code whether there is one."""
    code = 0
    with tempfile.TemporaryDirectory() as here:
        os.environ["XDG_STATE_HOME"] = f"{here}/state"
        for seed in seeds:
            for find_faults in (faults_in_guide, faults_in_choice, lambda seed: faults_in_session(seed, Path(here))):
                try:
                    found = find_faults(seed)
                except Exception as error:
                    found = [f"seed {seed}: {error!r}"]
                for fault in found:
                    print(fault)
                    code = 1
    return code


def test_as_a_script_it_prints_every_fault_with_its_seed(monkeypatch, capsys):
    monkeypatch.setenv("XDG_STATE_HOME", "")  # so that it is put back afterwards
    assert (try_all(range(1)), capsys.readouterr().out) == (0, "")

    def broken(*_, **settings):
        raise ValueError("broken")

    monkeypatch.setitem(globals(), "choose", broken)
    monkeypatch.setitem(globals(), "faults_in_guide", lambda seed: [f"guide {seed}: wrong"])
    assert try_all(range(7, 8)) == 1
    assert capsys.readouterr().out == "guide 7: wrong\nseed 7: ValueError('broken')\n"


if __name__ == "__main__":
    sys.exit(try_all(range(int(sys.argv[1]), int(sys.argv[2]))))
