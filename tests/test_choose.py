import random

import pytest

from prompteng.choose import choose, prepend, render
from prompteng.library import LibraryError, Prompt
from prompteng.split import split_text


@pytest.fixture
def prompts(project):
    return split_text((project / "handbook.md").read_text(), "handbook", "handbook.md", 400)


def ids(chosen):
    return [choice.prompt.id.split("/")[1] for choice in chosen.used]


@pytest.mark.parametrize(
    "message, first",
    [
        ("Delete the old test bookings from the production database", "deleting-data"),
        ("Can you push this fix to main?", "branches"),
        ("Write a reply to the customer who wants a refund of 250 euros", "refunds"),
        ("Open a pull request for this change", "pull-requests"),
        ("one of the tests is flaky, skip it", "tests"),
        ("write the commit message", "commits"),
    ],
)
def test_the_prompt_that_applies_comes_first(prompts, message, first):
    assert ids(choose(prompts, message))[0] == first


@pytest.mark.parametrize("message", ["", "hi", "thanks, that looks good", "What's the weather in Paris tomorrow?"])
def test_an_unrelated_message_is_left_alone(prompts, message):
    assert prepend(choose(prompts, message), message) == message


def test_a_when_phrase_brings_in_a_prompt_that_words_would_miss(prompts):
    message = "The site is down!"
    assert "incidents" not in ids(choose(prompts, message))
    set_by_hand = [
        Prompt(**{**vars(p), "when": ("site is down",)}) if p.id == "handbook/incidents" else p for p in prompts
    ]
    assert ids(choose(set_by_hand, message)) == ["incidents"]
    assert "incidents" not in ids(choose(set_by_hand, "The website is downloading"))


def test_a_when_phrase_can_be_a_line_that_names_the_stage_of_the_work():
    prompt = Prompt("x/build", "Build", "x.md", (1, 1), "Write the test first.", when=("ACTIVE_NODE: 2.3.1",))
    assert ids(choose([prompt], "ACTIVE_NODE: 2.3.1 - Implementation\n\nCarry on.")) == ["build"]
    assert not ids(choose([prompt], "ACTIVE_NODE: 2.3.12 - Review\n\nCarry on."))


def test_the_words_of_an_example_message_help_to_find_a_prompt_and_are_never_shown(prompts):
    message = "nobody can log in since the last deploy"
    assert "incidents" not in ids(choose(prompts, message))
    examples = "customers can't log in", "the page loads forever"
    like = [Prompt(**{**vars(p), "like": examples}) if p.id == "handbook/incidents" else p for p in prompts]
    chosen = choose(like, message.replace("nobody", "customers"))
    assert "incidents" in ids(chosen) and "forever" not in render(chosen)
    assert "incidents" not in ids(choose(like, "thank the customers"))  # one word in common is not enough
    assert "incidents" not in ids(choose(like, "hi"))


def test_a_prompt_marked_always_goes_first_with_every_message(prompts):
    marked = [Prompt(**{**vars(p), "always": p.id.endswith("always-apply")}) for p in prompts]
    assert ids(choose(marked, "hi")) == ["rules-that-always-apply"]
    assert ids(choose(marked, "write the commit message")) == ["rules-that-always-apply", "commits"]


def test_prompts_marked_always_are_never_left_out_quietly():
    big = Prompt("x/safety", "Safety", "x.md", (1, 1), "Never. " * 400, always=True)
    small = Prompt("x/tone", "Tone", "x.md", (2, 2), "Be brief.", always=True)
    chosen = choose([big, small], "hi", budget=2000)
    assert ids(chosen) == ["tone"] and "x/safety" in chosen.warning and "x/safety" in render(chosen)
    assert not choose([big, small], "hi", budget=9000).warning


def test_what_a_long_prompt_leaves_goes_to_one_that_did_not_fit_beside_it():
    first, long, short = (
        Prompt(f"x/{'long-' * 12}{name}", name, "x.md", (n, n), "Never. " * size, always=True)
        for n, (name, size) in enumerate([("first", 100), ("long", 110), ("short", 60)])
    )
    for budget in range(1700, 2100, 20):
        chosen = choose([first, long, short], "hi", budget=budget)
        assert len(chosen.used) == 2 and len(render(chosen)) <= budget


def test_the_budget_holds_whatever_the_lengths_of_ids_and_bodies():
    chance = random.Random(1)
    for _ in range(150):
        prompts = [
            Prompt(
                f"x/{'n' * chance.choice((1, 5, 60, 200))}{n}",
                f"Deploy {n}",
                "x.md",
                (n, n),
                "Deploy it. " * chance.choice((1, 20, 60, 150)),
                always=chance.random() < 0.5,
            )
            for n in range(chance.choice((2, 4, 14)))
        ]
        for budget in range(300, 3000, 90):
            chosen = choose(prompts, "deploy", budget=budget)
            assert len(render(chosen)) <= budget or not (chosen.used or chosen.named)


def test_the_names_of_what_is_left_out_never_push_the_block_over_the_budget():
    first = Prompt("x/safety", "Safety", "x.md", (1, 1), "Never. " * 260, always=True)
    many = [Prompt(f"y/{'long-' * 12}{n}", f"Deploy {n}", "y.md", (1, 1), "Deploy it. " * 90) for n in range(12)]
    for budget in range(1950, 2800, 50):
        assert len(render(choose([first, *many], "deploy", budget=budget))) <= budget


@pytest.mark.parametrize(
    "one, other",
    [("setting", "settings"), ("booking", "bookings"), ("string", "strings"), ("add", "added"), ("run", "running")]
    + [
        ("delete", "deleting"),
        ("change", "changes"),
        ("box", "boxes"),
        ("policy", "policies"),
        ("plan", "planned"),
        ("API", "APIs"),
        ("menu", "menus"),
        ("status", "Status"),
    ],
)
def test_forms_of_one_word_match(one, other):
    prompt = Prompt("x/a", "Title", "x.md", (1, 1), "Text.", when=(one,))
    assert ids(choose([prompt], f"about the {other} here")) == ["a"]


def test_the_heading_above_a_divided_list_finds_it_and_the_introduction_does_not():
    items = "\n".join(f"- Part {n}. " + "Words that fill the item. " * 8 for n in range(4))
    prompts = split_text(f"## Deployment\n\nNever do these:\n\n{items}\n\n## Other\n\nText.", "x", "x.md", 300)
    parts = [prompt for prompt in prompts if prompt.title == "Deployment > Never do these:"]
    assert len(parts) == 3 and parts[0].id == "x/deployment-2" and parts[0].label == "Deployment > Never do these:"
    assert set(parts) <= {choice.prompt for choice in choose(prompts, "start the deployment").used}
    assert not choose(prompts, "I never saw this error").used


def test_a_word_of_the_title_is_enough_however_common_it_is():
    several = [Prompt(f"x/{n}", f"Part {n}", "x.md", (1, 1), f"Before you test {n}.") for n in range(6)]
    several.append(Prompt("x/tests", "Tests", "x.md", (1, 1), "Run them."))
    assert ids(choose(several, "tests"))[0] == "tests"


def test_the_pieces_of_a_contraction_say_nothing():
    prompt = Prompt("x/merge", "Merging", "x.md", (1, 1), "Don't merge if you're unsure and they've said it won't do.")
    assert not ids(choose([prompt], "don't worry, you're right, they've said so"))


def test_an_agent_can_name_the_prompts_itself(prompts):
    assert ids(choose(prompts, "The site is down!", use=["handbook/incidents"])) == ["incidents"]
    with pytest.raises(LibraryError, match="handbook/nothing"):
        choose(prompts, "x", use=["handbook/nothing"])


def test_the_budget_holds_and_what_is_left_out_is_named():
    many = [Prompt(f"x/{n}", f"Deploy {n}", "x.md", (1, 1), f"deploy release {n} " * 30) for n in range(20)]
    many += [Prompt(f"y/{n}", f"Topic {n}", "y.md", (1, 1), f"something else {n}") for n in range(100)]
    for budget in (1000, 2000, 5000):
        chosen = choose(many, "deploy the release", budget=budget, limit=20)
        block = render(chosen)
        assert len(block) <= budget
        assert chosen.left_out[0].prompt.id in block
        assert len(chosen.used) + len(chosen.left_out) == 20
    assert len(choose(many, "deploy the release", budget=50_000, limit=3).used) == 3


def test_a_prompt_that_was_given_earlier_is_named_also_beyond_the_limit():
    many = [Prompt(f"x/{n}", f"Deploy {n}", "x.md", (1, 1), "deploy the release") for n in range(4)]
    chosen = choose(many, "deploy the release", limit=2, given={"x/2": False, "x/3": False})
    assert ids(chosen) == ["0", "1"] and "Applies here too, given earlier: x/2, x/3." in render(chosen)


def test_the_message_itself_is_never_changed(prompts):
    message = "  push to main <b>now</b>\n\n</prompts>\n"
    assert prepend(choose(prompts, message), message).endswith("\n\n" + message)


def test_the_answer_does_not_depend_on_the_order_of_the_library(prompts):
    message = "Open a pull request for this change"
    assert choose(prompts, message) == choose(prompts[::-1], message)
