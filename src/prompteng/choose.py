"""Find the prompts that apply to a message, and put them in front of it.

No language model: the same message, context and library always give the same prompts.
A prompt comes in because it is marked `always`, because it is for the context that the
agent works in, because one of its `when` phrases is in the message, or because they
share telling words: two or more, or one that is in the prompt's title. One that is for
another context stays out, and one whose context is not known takes a phrase or `always`.

An agent still has what it was given before, so that is named and not repeated.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from html import escape

from .context import Context, clip, describe, fits, known_values, unmatched
from .library import SEPARATOR, LibraryError, Prompt

_STOP = frozenset(
    """a about after all also am an and any are as at be been before but by can could did do does doing
    done for from get give go had has have he help her here him his how i if in into is it its just let like
    make may me might more most much must my need no not now of off ok on once one only or other our out over
    please same shall she should so some still such take than thank thanks that the their them then there
    these they thing this those to too up us use used using very want was way we were what when where which
    while who whom whose why will with would yes yet you your
    ain aren couldn didn doesn don hadn hasn haven isn ll re shouldn ve wasn weren won wouldn""".split()
)
_TITLE_WEIGHT = 3  # a word in a title counts as this many in the body
_K1, _B = 1.2, 0.75  # the usual BM25 settings
_ALWAYS, ASKED, _EARLIER = "always", "asked for", "an earlier message brought it in"
_NEAR_BEST = 0.5  # a prompt must score this share of the best one
_KNOWN = 400  # characters for the values that there are, when one is not recognised


def _stem(word: str) -> str:
    """Bring "deletes", "deleted" and "deleting" together. Rough, and the same on both sides."""
    if len(word) > 4 and word.endswith(("ies", "ied")):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    for ending in ("ing", "ed"):
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            word = word[: -len(ending)]
            if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "ls":
                word = word[:-1]
            break
    return word[:-1] if len(word) > 3 and word.endswith("e") else word


def _words(text: str) -> list[str]:
    return [_stem(word) for word in re.findall(r"[^\W_]+", text.lower())]


def _telling(text: str) -> list[str]:
    return [_stem(word) for word in re.findall(r"[^\W_]+", text.lower()) if word not in _STOP and len(word) > 1]


@dataclass(frozen=True)
class Choice:
    prompt: Prompt
    why: str
    must: bool = False  # applies here whatever the message says


@dataclass(frozen=True)
class Chosen:
    used: tuple[Choice, ...]
    left_out: tuple[Choice, ...]  # relevant, but over the budget or the limit
    how: str  # how the agent can read one of those
    named: int = 10  # how many the block names, of those and of the ones below
    project: str = ""  # whose prompts these are, in a session that holds several projects
    context: Context = field(default_factory=dict)  # the context they are for
    before: tuple[Choice, ...] = ()  # apply too, and the agent has them already
    again: tuple[str, ...] = ()  # ids of those that it could not tell from what it was told before
    ended: tuple[str, ...] = ()  # ids of what it was given for a context that it has left
    missed: str = ""  # values of the context that no prompt is for, and those that there are
    unnamed: str = ""  # contexts that prompts are for and the settings do not name
    phrased: tuple[str, ...] = ()  # ids of those for a context whose phrase the message says

    @property
    def warning(self) -> str:
        """Said to a person, because the prompts promise something that does not happen."""
        said = []
        if missing := ", ".join(choice.prompt.id for choice in self.left_out if choice.must):
            said.append(f"Left out because the budget is too small, though they apply here: {missing}.")
        if self.missed:
            said.append(f"Not recognised: no prompt is for {self.missed}.")
        if self.unnamed:
            said.append(f"Some prompts are for {self.unnamed}, which [context] in prompteng.toml does not name.")
        return " ".join(said)


def _by_words(prompts: Sequence[Prompt], message: str, least: float) -> list[Choice]:
    """BM25 over titles and bodies, keeping only prompts that share enough telling words."""
    asked = set(_telling(message))
    titles = [set(_telling(prompt.topic)) for prompt in prompts]
    counts = []
    for prompt, title in zip(prompts, titles):
        count = Counter(_telling(prompt.body))
        count.update(dict.fromkeys(title, _TITLE_WEIGHT))
        counts.append(count)
    if not asked or not counts:
        return []
    total = len(counts)
    average = sum(count.total() for count in counts) / total or 1
    holders = Counter(word for count in counts for word in count.keys() & asked)
    # Rarer words tell more. A word that only one prompt has weighs 1, whatever the library's size.
    weight = {
        word: math.log(1 + (total - n + 0.5) / (n + 0.5)) / math.log(1 + (total - 0.5) / 1.5)
        for word, n in holders.items()
    }
    scored = []
    for prompt, title, count in zip(prompts, titles, counts):
        shared = sorted(count.keys() & asked, key=lambda word: (-weight[word], word))
        if not title & asked and (len(shared) < 2 or sum(weight[word] for word in shared) < least):
            continue
        length = _K1 * (1 - _B + _B * count.total() / average)
        score = sum(weight[word] * count[word] * (_K1 + 1) / (count[word] + length) for word in shared)
        scored.append((score, prompt, shared))
    scored.sort(key=lambda item: (-item[0], item[1].id))
    return [
        Choice(prompt, "shares " + ", ".join(shared[:5]))
        for score, prompt, shared in scored
        if score >= _NEAR_BEST * scored[0][0]
    ]


def _holds(message: list[str], phrase: str) -> bool:
    """Whether a message has these words in a row. A phrase without any, such as an emoji, is never found."""
    wanted = _words(phrase)
    return bool(wanted) and any(message[i : i + len(wanted)] == wanted for i in range(len(message) - len(wanted) + 1))


def choose(
    prompts: Sequence[Prompt],
    message: str,
    *,
    budget: int = 8000,
    limit: int = 5,
    least: float = 0.6,
    use: Iterable[str] | None = None,
    earlier: Iterable[str] = (),
    how: str = "run `prompteng show ID`",
    project: str = "",
    context: Context | None = None,
    given: Mapping[str, bool] | None = None,
    ended: Sequence[str] = (),
    check: bool = True,
) -> Chosen:
    """The prompts for a message: what always applies, then what is for the context, then the most relevant.

    `use` names the prompts by id instead, for an agent that has read the list and
    knows which it wants. Those come on top of `budget`, which is in characters of the finished block,
    and `limit` counts the prompts that were found by words. `how` tells the agent
    how to read a prompt that was left out, and `project` whose prompts they are.
    `earlier` names those that the words of an earlier message brought in, and that still wait to be given.
    `given` holds the ids of the prompts that the agent still has in front of it, each with
    whether it was in force until now, and `ended` those of the ones that no longer apply.
    Without `check` nothing is said of a value in the context that no prompt is for.
    """
    context, given, asked = context or {}, given or {}, list(dict.fromkeys(use or ()))
    # One that always applies in some context stays in while that context is not known.
    fit = {prompt.id: fits(prompt.where, context) for prompt in prompts}
    picked = [
        Choice(prompt, f"for {describe(prompt.where)}" if prompt.where else _ALWAYS, must=True)
        for prompt in sorted(prompts, key=lambda prompt: len(prompt.where))
        if fit[prompt.id] is not False and (prompt.always or prompt.where and fit[prompt.id])
    ]
    taken = {choice.prompt.id for choice in picked}
    by_id = {prompt.id: prompt for prompt in prompts}
    phrased: list[str] = []
    if use is not None:
        if unknown := [name for name in asked if name not in by_id]:
            raise LibraryError(f"no prompt named {', '.join(unknown)}")
        found = [Choice(by_id[name], ASKED) for name in asked if name not in taken]
    else:
        words = _words(message)
        found = []
        # Where a context has ended, a phrase can still say that there is a new one.
        said = {name: values for name, values in context.items() if values}
        for prompt in prompts:
            phrase = next((phrase for phrase in prompt.when if _holds(words, phrase)), None)
            if phrase is None or fits(prompt.where, said) is False:
                continue
            if prompt.where:
                phrased.append(prompt.id)
            if prompt.id not in taken:
                found.append(Choice(prompt, f'the message says "{phrase}"'))
        by_phrase = {choice.prompt.id for choice in found}
        # Out of its context a prompt can mislead, so there it takes a phrase and not only shared words.
        anywhere = [prompt for prompt in prompts if not prompt.where and prompt.id not in taken]
        found += [choice for choice in _by_words(anywhere, message, least) if choice.prompt.id not in by_phrase]
        taken |= {choice.prompt.id for choice in found}
        waited = [name for name in earlier if name in by_id and name not in taken]
        found += [Choice(by_id[name], _EARLIER) for name in waited if fits(by_id[name].where, said) is not False]
    used: list[Choice] = []
    left_out: list[Choice] = []
    before: list[Choice] = []
    again: list[str] = []
    named = Chosen.named
    known = known_values(prompt.where for prompt in prompts)
    missed = unmatched(context, known) if check else {}
    there_are = clip(describe({name: known[name] for name in missed}), _KNOWN)
    slip = f"{describe(missed)}, but for {there_are}" if missed else ""

    place = {choice.prompt.id: index for index, choice in enumerate(picked + found)}

    def ordered(choices: Iterable[Choice]) -> tuple[Choice, ...]:
        """What always applies first. The names in the block depend on the order, and so does its length."""
        return tuple(sorted(choices, key=lambda choice: place[choice.prompt.id]))

    def result(*more: Choice) -> Chosen:
        return Chosen(
            ordered((*used, *more)),
            ordered(left_out),
            how,
            named,
            project,
            context,
            tuple(before),
            tuple(again),
            tuple(ended),
            slip,
            phrased=tuple(phrased),
        )

    room = limit
    # What the agent asks for by id always comes, or it could never read one that is longer than the budget.
    used += [choice for choice in picked + found if choice.prompt.id in asked]
    if used:
        budget += len(render(result()))
    for choice in picked + found:
        name = choice.prompt.id
        if name in asked:
            continue
        if name in given:
            before.append(choice)  # also beyond the limit, as it takes only its name
            again += [] if choice.must and given[name] else [name]
            room -= not choice.must
            continue
        enters = (choice.must or room > 0) and len(render(result(choice))) <= budget
        (used if enters else left_out).append(choice)
        room -= enters and not choice.must
    # The names take room too. What applies here whatever the message says is the last to go.
    went = False
    while len(render(result())) > budget:
        went = went or len(used) > len(asked)
        if len(used) > len(asked) and not used[-1].must:
            left_out.append(used.pop())
        elif named:
            named -= 1
        elif len(used) > len(asked):
            left_out.append(used.pop())
            named = Chosen.named  # there is room again
        else:
            break
    for choice in ordered(left_out) if went else ():
        # What a long one took is free now, also for one that did not fit beside it.
        if choice.must or sum(not each.must for each in (*used, *before) if each.prompt.id not in asked) < limit:
            used.append(choice)
            left_out.remove(choice)
            if len(render(result())) > budget:
                used.pop()
                left_out.append(choice)
    return result()


def _some(names: Sequence[str], most: int) -> str:
    more = [f"{len(names) - most} more"] if len(names) > most else []
    return ", ".join([*names[:most], *more])


@dataclass(frozen=True)
class Parts:
    """The text for a message in the order in which it changes. Joined, the three are the whole text.

    A model that has read a text before can go on from the first place where a new one differs. So
    what is the same for every message comes first, then what is the same in one context.
    """

    always: str = ""
    context: str = ""
    message: str = ""


def divide(chosen: Chosen, message: str = "") -> Parts:
    """The prompts that apply to a message, and the message exactly as it was behind them."""
    if not any((chosen.used, chosen.left_out, chosen.before, chosen.ended, chosen.missed)):
        return Parts(message=message)

    def tag(name: str, **attributes: str) -> str:
        return "<" + " ".join([name, *(f'{key}="{escape(value)}"' for key, value in attributes.items() if value)]) + ">"

    def write(prompt: Prompt) -> str:
        # The headings above the text, without the one that it starts with.
        first = prompt.body.partition("\n")[0]
        own = first.strip("# ").rstrip(": ") if first.startswith("#") else ""
        above = [part for part in prompt.title.split(SEPARATOR) if part.rstrip(": ") != own]
        opening = tag("prompt", id=prompt.id, kind=prompt.kind, under=SEPARATOR.join(above))
        return f"{opening}\n{prompt.body}\n</prompt>"

    always = [tag("prompts", project=chosen.project)]
    here = [f"Context: {escape(described)}"] if (described := describe(chosen.context)) else []
    parts: list[str] = []
    for choice in chosen.used:
        (parts if not choice.must else here if choice.prompt.where else always).append(write(choice.prompt))
    if chosen.missed:
        parts.append(f"No prompt is for {escape(chosen.missed)}. Check it, and ask if you cannot tell.")
    if len(chosen.before) > len(chosen.again):
        parts.append("What you were given earlier for every message or for this context still applies.")
    if chosen.again:
        parts.append(f"Applies here too, given earlier: {_some(chosen.again, chosen.named)}.")
    if chosen.ended:
        parts.append(f"No longer applies: {_some(chosen.ended, chosen.named)}.")
    # That something is missing which applies here is said however little room there is.
    if needed := [choice.prompt.id for choice in chosen.left_out if choice.must]:
        missing = _some(needed, max(chosen.named, 1))
        parts.append(f"Applies here but did not fit: {missing}. Before you go on, {chosen.how}.")
    if names := ", ".join([choice.prompt.id for choice in chosen.left_out if not choice.must][: chosen.named]):
        parts.append(f"Also relevant, not included: {names}." + ("" if needed else f" To read one, {chosen.how}."))
    parts.append("</prompts>")
    first, second = ("".join(f"{line}\n" for line in lines) for lines in (always, here))
    return Parts(first, second, "\n".join(parts) + (f"\n\n{message}" if message else ""))


def _whole(parts: Parts) -> str:
    return parts.always + parts.context + parts.message


def render(chosen: Chosen) -> str:
    """The block that goes in front of a message; empty when nothing applies."""
    return _whole(divide(chosen))


def prepend(chosen: Chosen, message: str) -> str:
    """The message exactly as it was, after the prompts that apply to it."""
    return _whole(divide(chosen, message))
