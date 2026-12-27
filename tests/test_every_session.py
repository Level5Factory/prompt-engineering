"""Every session that a small project can have, tried on the code itself.

A session is a row of events: messages that reach the agent, that it gets just before it is interrupted, that never
reach it, or that are about another project; work in this one; a compaction. The search goes from each state that the
session can be in through every event, until no new state turns up. So within these limits it is a proof and no sample:
the prompts and messages below, and texts that come anew after six messages in place of ten, or after three where six
take too long. A fault that needs more messages in a row stays hidden: with three, one that needs five did. It says
nothing of the files that a session is kept in, of prompts that change, or of a budget that is too small.
test_random.py tries some of that.

`Agent` holds what is true, whatever the session believes: the texts in front of the agent, and what it was told
applies. A fault comes with the shortest row of events that leads to it.
"""

from collections import deque
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

import pytest

from prompteng import session
from prompteng.choose import choose
from prompteng.config import Config
from prompteng.context import fits
from prompteng.library import Prompt
from prompteng.session import Session

MOST = 30_000  # states, more than twice what is needed: a session that never comes to an end of them is a fault too
KEPT = "context _given _last _unsure _unsaid _quiet _moved _messages _begun waiting _waited".split()
BESIDE = {"config", "name", "how", "how_context", "failures", "_said", "_file"}  # they choose no prompt


def prompt(name: str, body: str, **settings) -> Prompt:
    return Prompt(name, name.title(), "guide.md", (1, 1), body, **settings)


ALWAYS = prompt("always", "Ask first.", always=True)
BUILD = prompt("build", "Small steps.", where=(("stage", ("build",)),))
SHIP = prompt("ship", "Tell the team.", where=(("stage", ("ship",)),), when=("go live",))
FAILED = prompt("failed", "Read the first line.", where=(("situation", ("failed",)),))
FRUIT = prompt("fruit", "Peel the apple and the pear.")
STAGES = ("", "STAGE: build\n", "STAGE: ship\n")
PROJECTS = {  # the prompts, what can stand above a message, what it can say, and after how many a text comes anew
    "stages": ([ALWAYS, BUILD, SHIP], STAGES, ("hello", "go live"), 6),
    "a situation within a stage": ([BUILD, FAILED], (*STAGES, "SITUATION: failed\n"), ("hello",), 6),
    "words": ([SHIP, FRUIT], STAGES[1:], ("hello", "go live", "apple and pear"), 3),
    "a stage that is left for none": ([SHIP], ("STAGE: \n", STAGES[2]), ("hello", "go live"), 6),
}


@dataclass(frozen=True)
class Agent:
    has: frozenset = frozenset()  # texts in front of it
    follows: frozenset = frozenset()  # what it was told applies
    surely: frozenset = frozenset()  # texts that the session can know it has
    owed: frozenset = frozenset()  # what a message brought in while the agent worked elsewhere
    excused: frozenset = frozenset()  # in force without its knowledge, which the guide allows: at most too strict
    works: bool = False  # it has a turn, so it can come to work here


def copied(value):
    return value.copy() if isinstance(value, dict | set | list) else value


def state(of: Session) -> tuple:
    def plain(value):
        return frozenset(value) if isinstance(value, set) else tuple(value) if isinstance(value, list) else value

    kept = {name: plain(getattr(of, name)) for name in KEPT}
    kept["context"] = tuple(sorted(of.context.items()))
    kept["_given"], kept["_last"] = frozenset(name for name, _ in of._given), frozenset(of._last)
    return tuple(kept.values())


def after(event: tuple, now: Session) -> tuple:
    """What the session chooses at an event, and the ids that this puts in force."""
    kind, message = event
    before = {entry["id"] for entry in now.in_force}
    if kind == "compaction":
        now.compacted()
    elif kind == "work" and now.waiting is None:
        now.arrived()
        return None, set()
    if kind == "elsewhere":
        chosen = now.choose(message)
        now.hold(chosen)
    else:
        chosen = now.for_message(message, 8000) if message else now.catch_up()
        now.accept(chosen, sure=kind in ("compaction", "work"), message=bool(message))
        if kind == "reaches":
            now.arrived()
    return chosen, {entry["id"] for entry in now.in_force} - before


def judge(agent: Agent, event: tuple, step: tuple, prompts: list) -> tuple[Agent, list[str]]:
    """What the agent has after an event, and what is wrong with it."""
    kind, _ = event
    chosen, new, now, due_anew = step
    if chosen is None:
        return agent, []
    faults = []
    has, follows, surely = set(agent.has), set(agent.follows), set(agent.surely)
    owed, excused = set(agent.owed), set(agent.excused)
    if kind == "compaction":
        has, surely = set(), set()
    if due_anew:
        surely = set()
    used, before = ({choice.prompt.id for choice in choices} for choices in (chosen.used, chosen.before))
    unfit = {each.id for each in prompts if fits(each.where, chosen.context) is False}
    must = {each.id for each in prompts if each.id not in unfit and (each.always or each.where)} - {
        each.id for each in prompts if not each.always and fits(each.where, chosen.context) is None
    }
    by_words = {choice.prompt.id for choice in (*chosen.used, *chosen.before) if not choice.must}
    if chosen.left_out:
        faults.append("a prompt was left out, though there is room for all")
    if kind == "elsewhere":
        owed |= by_words | set(chosen.phrased)
        excused |= new
    else:
        if must - used - before:
            faults.append("a prompt applies here and is nowhere")
        if owed - unfit - used - before:
            faults.append("what waited for the agent did not come")
        if due_anew and before:
            faults.append("a text was not given anew after so many messages")
        if used & surely:
            faults.append("a text came again that the agent still had")
        if kind == "never":
            surely -= used
            excused |= by_words  # the words of a lost message can bring in what stays in force
        else:
            if before - has:
                faults.append("a text was said to be there and was not")
            for name in before - set(chosen.again) - follows:
                faults.append(f"{name} was said to apply still, though the agent was told that it does not")
            has |= used
            follows = (follows | used | set(chosen.again)) - set(chosen.ended)
            owed = set()
            surely = surely - used if kind == "interrupted" else surely | used
            force = {entry["id"] for entry in now.in_force}
            excused &= force
            if follows - force:
                faults.append("the agent still follows what has ended")
            if force - follows - excused:
                faults.append("the verifier holds the agent to what it was not told")
    works = agent.works if kind == "compaction" else kind in ("reaches", "elsewhere", "work")
    held = frozenset(has), frozenset(follows), frozenset(surely), frozenset(owed), frozenset(excused)
    return Agent(*held, works), faults


def search(prompts: list, tops: tuple, words: tuple) -> tuple[int, dict[str, list]]:
    """The number of states, and each fault of the first state that has any, with the events that lead to it."""
    settings = {"contexts": {"stage": "STAGE", "situation": "SITUATION"}, "within": {"situation": ("stage",)}}
    first = Session(Config(Path("/"), (Path("/prompts"),), **settings), "x", keep=False)
    assert vars(first).keys() == {*KEPT, *BESIDE}  # with a part that is not named here, two states would count as one
    messages = [f"{top}\n{text}" for top, text in product(tops, words)]
    events = [*product(("reaches", "interrupted", "never", "elsewhere"), messages), ("work", ""), ("compaction", "")]
    start = state(first), Agent()
    came: dict = {start: None}
    waiting, known = deque([start]), {start[0]: first}
    faults: dict[str, list] = {}
    steps: dict = {}  # the session's own part of a step, which is the same whatever is true of the agent
    while waiting and not faults and len(came) < MOST:
        here = waiting.popleft()
        for event in events:
            if event[0] == "work" and not here[1].works:
                continue
            if (here[0], event) not in steps:
                now, before = Session.__new__(Session), known[here[0]]
                now.__dict__ = {name: copied(value) for name, value in vars(before).items()}
                steps[here[0], event] = (*after(event, now), now, before._messages >= session._AGAIN), state(now)
                known.setdefault(state(now), now)
            step, reached = steps[here[0], event]
            agent, wrong = judge(here[1], event, step, prompts)
            for fault in wrong:
                if fault not in faults:
                    way, at = [event], here
                    while came[at]:
                        at, earlier = came[at]
                        way.insert(0, earlier)
                    faults[fault] = way
            if (reached, agent) not in came:
                came[reached, agent] = here, event
                waiting.append((reached, agent))
    return len(came), faults


@pytest.fixture
def searched(monkeypatch):
    def run(name):
        prompts, tops, words, again = PROJECTS[name]
        monkeypatch.setattr(session, "load", lambda *_: prompts)
        monkeypatch.setattr(session, "_AGAIN", again)
        return search(prompts, tops, words)

    return run


@pytest.mark.parametrize("name", PROJECTS)
def test_no_session_loses_or_repeats_a_prompt(name, searched):
    states, faults = searched(name)
    assert not faults, "\n".join(f"{fault}, after {way}" for fault, way in faults.items())
    assert 100 < states < MOST  # it went on until no new state turned up, and did not stop at the first ones


def choosing(changes, **results):
    """`choose` with other settings than the session gave it, or with another result."""

    def broken(*args, **settings):
        return replace(choose(*args, **settings | changes(settings)), **results)

    return broken


@pytest.mark.parametrize(
    "where, name, broken, fault",
    [
        (Session, "_drop_unsure", lambda now: now._unsure.clear(), "a text was said to be there and was not"),
        (Session, "_forget_texts", lambda now: None, "a text was said to be there and was not"),
        (Session, "_has", lambda now, one: one.id in {*now._last} - now._unsure, "a text was not given anew"),
        (Session, "arrived", lambda now: None, "a text came again that the agent still had"),
        (Session, "_owed", lambda now: [], "what waited for the agent did not come"),
        (Session, "_applying", lambda now, _: now.in_force, "the verifier holds the agent to what it was not told"),
        (session, "choose", choosing(lambda _: {"ended": ()}), "the agent still follows what has ended"),
        (session, "choose", choosing(lambda _: {"limit": 0}), "a prompt was left out, though there is room for all"),
        (session, "choose", choosing(lambda _: {}, used=()), "a prompt applies here and is nowhere"),
        (session, "choose", choosing(lambda has: {"given": dict.fromkeys(has["given"], True)}), "said to apply still"),
    ],
)
def test_the_search_finds_what_is_broken_on_purpose(where, name, broken, fault, searched, monkeypatch):
    monkeypatch.setattr(where, name, broken)
    assert any(fault in found for found in searched("words")[1])


def test_the_search_finds_a_prompt_left_out_of_what_waits(searched, monkeypatch):
    first = choosing(lambda has: {"limit": 0} if has["earlier"] == () else {})  # only while the agent works elsewhere
    monkeypatch.setattr(session, "choose", first)
    assert [way[-1][0] for way in searched("words")[1].values()] == ["elsewhere"]
