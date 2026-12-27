"""How many of the sections that a message needs its words bring in, for two invented organisations.

`choosing/NAME.md` is a guide for agents. `choosing/NAME.json` has 90 messages, written by somebody who had not seen
the guide, because messages by its author repeat its words and flatter the result. Two readers then said, each alone
and by meaning, which sections an agent has to know before it starts: `needs` are those that both named, and `perhaps`
those that one did. `choosing/NAME.like.json` has six example messages for each section, for the setting `like`. Their
author had the guide and had not seen the 90. The writers and the readers were language models.

The numbers are written down in choosing.json. A test fails when one of them changes by more than a little, so that no
change to the choosing goes by without its effect. `python tests/test_choosing.py` writes new ones, and with `show` it
prints each message that misses something. Don't tune on both guides: take one, and look at the other last.
"""

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from prompteng.choose import choose
from prompteng.library import Prompt
from prompteng.split import split_text

HERE = Path(__file__).parent / "choosing"
WRITTEN = HERE.parent / "choosing.json"
NAMES = ("lockers", "library")
LITTLE = 0.01


def prompts_of(name: str) -> list[Prompt]:
    return split_text((HERE / f"{name}.md").read_text(encoding="utf-8"), name, f"{name}.md")


def rows_of(name: str) -> list[dict]:
    return json.loads((HERE / f"{name}.json").read_text(encoding="utf-8"))


def sections_in(prompt: Prompt) -> set[str]:
    """Short sections stay together in one prompt, so a prompt can hold several."""
    return {line[4:] for line in prompt.body.splitlines() if line.startswith("### ")} or {prompt.topic}


def with_examples(name: str) -> list[Prompt]:
    """The prompts, each with the example messages of its sections."""
    examples = json.loads((HERE / f"{name}.like.json").read_text(encoding="utf-8"))
    return [
        replace(prompt, like=tuple(each for section in sorted(sections_in(prompt)) for each in examples[section]))
        for prompt in prompts_of(name)
    ]


def measure(name: str, prompts: list[Prompt], show: bool = False) -> dict[str, float]:
    rows = rows_of(name)
    found = needed = given = useful = nothing = quiet = whole = asking = size = 0
    for row in rows:
        chosen = [choice.prompt for choice in choose(prompts, row["message"]).used]
        needs, perhaps = set(row["needs"]), set(row.get("perhaps", ()))
        got = {section for prompt in chosen for section in sections_in(prompt)}
        found, needed = found + len(got & needs), needed + len(needs)
        asking, whole = asking + bool(needs), whole + bool(needs and needs <= got)
        given, useful = (
            given + len(chosen),
            useful + sum(bool(sections_in(each) & (needs | perhaps)) for each in chosen),
        )
        if not needs | perhaps:
            nothing, quiet = nothing + 1, quiet + (not chosen)
        size += sum(len(prompt.body) for prompt in chosen)
        if show and needs - got:
            print(f"{name}: {row['message'][:90]!r}\n  misses {sorted(needs - got)}\n  has {sorted(got)}")
    return {
        "of the sections that are needed, found": round(found / needed, 3),
        "of the messages that need some, with all of them": round(whole / asking, 3),
        "of the prompts that come, of use": round(useful / given, 3),
        "of the messages that need none, left alone": round(quiet / nothing, 3),
        "characters for a message": round(size / len(rows)),
    }


def measures(name: str, show: bool = False) -> dict[str, dict[str, float]]:
    return {
        name: measure(name, prompts_of(name), show),
        f"{name}, with example messages": measure(name, with_examples(name)),
    }


@pytest.mark.parametrize("name", NAMES)
def test_no_change_to_the_choosing_goes_by_without_its_effect(name):
    written = json.loads(WRITTEN.read_text(encoding="utf-8"))
    changed = {
        (way, what): (written[way].get(what), value)
        for way, now in measures(name).items()
        for what, value in now.items()
        if abs(value - written[way].get(what, 0)) > LITTLE * max(value, 1)
    }
    assert not changed, "If this is right, run `python tests/test_choosing.py`, and say why in the pull request."


@pytest.mark.parametrize("name", NAMES)
def test_every_section_that_a_reader_named_is_in_one_prompt(name):
    sections = [section for prompt in prompts_of(name) for section in sections_in(prompt)]
    assert len(sections) == len(set(sections)) == 58
    assert not {each for row in rows_of(name) for each in (*row["needs"], *row.get("perhaps", ()))} - set(sections)


if __name__ == "__main__":
    numbers = {way: now for name in NAMES for way, now in measures(name, show="show" in sys.argv).items()}
    print(json.dumps(numbers, indent=2))
    WRITTEN.write_text(json.dumps(numbers, indent=2) + "\n", encoding="utf-8")
