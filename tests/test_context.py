"""Prompts by context, with the starter guide in examples/playbook as the source."""

import json
import re
import shlex
import shutil
import tomllib
from pathlib import Path
from textwrap import dedent

import pytest
from conftest import sent
from test_claude_code import hook  # noqa: F401

from prompteng.choose import choose, render
from prompteng.cli import main
from prompteng.config import ConfigError, find
from prompteng.context import fits, follow, from_message
from prompteng.library import LibraryError, Prompt, load
from prompteng.session import Session

PLAYBOOK = Path(__file__).parent.parent / "examples" / "playbook"
CONTEXT = "[context]" + (PLAYBOOK / "prompteng.toml").read_text().partition("[context]")[2]
LONG = "word " * 300
COMMENT = "<!-- prompt: role=builder -->\n"
SOURCE = f"# Guide\n\n{COMMENT}## One\n\n{LONG}\n\n## Two\n\n{LONG}\n"
BUILDER = {"stage": ("build",), "role": ("builder",)}
REVIEWER = {"stage": ("review",), "role": ("reviewer",)}
FOR_BUILDER = ["in-every-step", "building", "builder", "before-you-hand-over-your-change"]
RULES = [Prompt(f"x/{n}", n, "x.md", (1, 1), f"{n} " * 60, always=True) for n in ("one", "two", "three")]


@pytest.fixture
def playbook(project):
    """The project of the other tests, with the contexts and the prompts of the starter guide."""
    shutil.copy(PLAYBOOK / "playbook.md", project)
    with (project / "prompteng.toml").open("a") as file:
        file.write(CONTEXT)
    assert main(["split", "playbook.md"]) == 0
    return project


def open_session(playbook):
    """As each hook and each command does, from what is kept in the session's file."""
    return Session(find(playbook), "s1")


@pytest.fixture
def session(playbook):
    return open_session(playbook)


def names(prompts):
    return [prompt.id.split("/")[1] for prompt in prompts]


def used(chosen):
    return names(choice.prompt for choice in chosen.used)


def heard(project):
    """The prompts that the verifier was last told of, each once."""
    ids = [prompt["id"] for prompt in sent(project)["prompts"]]
    assert len(ids) == len(set(ids))
    return [name.removeprefix("playbook/") for name in ids]


@pytest.fixture
def say(playbook, hook):  # noqa: F811
    """What Claude Code puts beside a message. The agent works on after it, unless it may be `lost`."""

    def say(message, lost=False):
        reply = hook("UserPromptSubmit", prompt=message)
        if not lost:
            hook("Stop", last_assistant_message="Done.")
        return reply.get("hookSpecificOutput", {}).get("additionalContext", "").replace("playbook/", "")

    return say


def told(said):
    """What that says of the prompts by name: which have a text, which apply again and which no longer do."""
    names = [re.search(f"^{start}: (.+)[.]$", said, re.MULTILINE) for start in ("Applies .+ earlier", "No longer .+")]
    return re.findall('<prompt id="(.+?)"', said), *(found[1].split(", ") if found else [] for found in names)


def add_setting(project, line):
    file = project / "prompteng.toml"
    file.write_text(f"{line}\n{file.read_text()}")


def split(project, text):
    (project / "guide.md").write_text(text)
    assert main(["split", "guide.md"]) == 0
    return {name: prompt for prompt in load(project / "prompts") for name in names([prompt])}


# What a source says about its sections


def test_a_comment_above_a_heading_says_what_the_section_is_for(playbook):
    prompts = split(
        playbook,
        '# Guide\n\n<!-- prompt: always when="roll out" -->\n## Release\n\nZero.\n\n'
        "<!-- prompt: kind=check -->\n### Try it\n\nHalf.\n\n"
        "<!-- prompt: stage=2 role=Builder,Verifier kind=guardrail rule=pack/one -->\n## Outer\n\nOne.\n\n"
        '<!-- prompt: stage=2.3 always when="ship it" when="go live" -->\n### Inner\n\nTwo.\n\n'
        "## Other\n\nThree.\n",
    )
    outer, inner, other = prompts["outer"], prompts["inner"], prompts["other"]
    assert (dict(outer.where), outer.kind, outer.rule) == (
        {"stage": ("2",), "role": ("Builder", "Verifier")},
        "guardrail",
        "pack/one",
    )
    assert (dict(inner.where), inner.kind) == ({"stage": ("2.3",), "role": ("Builder", "Verifier")}, "guardrail")
    assert (inner.when, inner.always, outer.when, outer.always) == (("ship it", "go live"), True, (), False)
    assert (prompts["try-it"].when, prompts["try-it"].always, prompts["try-it"].kind) == (("roll out",), True, "check")
    assert (other.where, other.kind, other.rule) == ((), "", "")
    assert not any("<!--" in prompt.body for prompt in prompts.values())
    assert outer.body == "## Outer\n\nOne."


@pytest.mark.parametrize(
    "comment, says",
    [
        ("stagee=2", "line 3: 'stagee' is not a context of this project"),
        ("stage", "line 3: 'stage' is not a setting"),
        ("stage=", "line 3: 'stage=' is not a setting"),
        ("stage=,", "line 3: 'stage=,' is not a setting"),
        ('when="ship', "line 3: "),
    ],
)
def test_a_slip_in_a_comment_is_refused_and_changes_nothing(playbook, capsys, comment, says):
    before = load(playbook / "prompts")
    (playbook / "playbook.md").write_text(f"# Guide\n\n<!-- prompt: {comment} -->\n## Section\n\nText.\n")
    assert main(["split", "playbook.md"]) == 2
    assert says in capsys.readouterr().err
    assert load(playbook / "prompts") == before


def test_a_comment_that_is_above_no_heading_is_refused_and_one_in_a_code_block_is_text(playbook, capsys):
    (playbook / "guide.md").write_text("# Guide\n\n<!-- prompt: stage=2 -->\nText.\n")
    assert main(["split", "guide.md"]) == 2 and "right above a heading" in capsys.readouterr().err
    prompts = split(playbook, "# Guide\n\n```\n<!-- prompt: nonsense -->\n# Not a heading\n```\n")
    assert "nonsense" in prompts["guide"].body


def test_settings_that_leave_the_source_leave_the_prompts(playbook, capsys):
    assert split(playbook, SOURCE.replace("role=builder", "role=builder when=ship"))["one"].when
    plain = SOURCE.replace(COMMENT, "")
    (playbook / "guide.md").write_text(plain)
    assert main(["split", "guide.md", "--check"]) == 1
    one = split(playbook, plain)["one"]
    assert (one.where, one.when, one.from_source) == ((), (), False)


def test_an_empty_prompt_is_no_fault(playbook):
    file = playbook / "prompts" / "playbook" / "in-every-step.md"
    file.write_text(file.read_text().split("\n+++\n")[0] + "\n+++\n")
    assert '<prompt id="playbook/in-every-step"' in render(Session(find(playbook)).choose("hello"))


def test_a_source_that_has_settings_decides_them_all(playbook, capsys):
    file = playbook / "prompts" / "playbook" / "commits.md"
    file.write_text(file.read_text().replace("always = false", "always = true"))
    guide = playbook / "playbook.md"
    guide.write_text(guide.read_text().replace("<!-- prompt: always kind", "<!-- prompt: kind"))
    assert main(["split", "playbook.md"]) == 0
    assert not [prompt.id for prompt in load(playbook / "prompts") if prompt.always]
    # Settings made by hand before the source had any are told, not dropped in silence.
    plain = SOURCE.replace(COMMENT, "")
    split(playbook, plain)
    file = playbook / "prompts" / "guide" / "two.md"
    file.write_text(file.read_text().replace("when = []", 'when = ["ship it"]'))
    assert split(playbook, plain)["two"].when == ("ship it",)
    capsys.readouterr()
    assert split(playbook, SOURCE)["two"].when == ()
    assert 'set by hand in guide/two is not kept: when="ship it". Now: nothing' in capsys.readouterr().out


def test_example_messages_are_a_setting_like_the_others(playbook, capsys):
    plain, like = SOURCE.replace(COMMENT, ""), ("it is broken", "nothing works")
    assert split(playbook, plain)["two"].like == ()
    file = playbook / "prompts" / "guide" / "two.md"
    file.write_text(file.read_text().replace("always = ", f"like = {json.dumps(like)}\nalways = "))
    assert split(playbook, plain)["two"].like == like and "by hand" not in capsys.readouterr().out
    assert main(["list"]) == 0
    assert "guide/two" in (listed := capsys.readouterr().out) and "broken" not in listed
    above = SOURCE.replace("role=builder", 'role=builder like="it is slow" like="it takes forever"')
    prompts = split(playbook, above)
    assert (prompts["one"].like, prompts["two"].like) == (("it is slow", "it takes forever"), ())
    said = 'set by hand in guide/two is not kept: like="it is broken" like="nothing works". Now: nothing'
    assert said in capsys.readouterr().out
    file.write_text(file.read_text().replace("always = ", 'like = ["?"]\nalways = '))
    with pytest.raises(LibraryError, match="like must be a list of words or phrases"):
        load(playbook / "prompts")


def test_prompts_that_were_split_before_there_were_example_messages_still_match_their_source():
    where = (("role", ("builder",)),)
    prompt = Prompt("x/a", "A", "x.md", (1, 1), "Text.", when=("ship it",), where=where, kind="k")
    assert prompt.settings_digest == "d784a142e2c173c7"  # as version 0.1.0a1 wrote it


def test_always_is_said_above_the_headings_where_the_source_has_settings(playbook, capsys):
    two = split(playbook, SOURCE)["two"]
    assert main(["split", "guide.md", "--always", "two"]) == 2
    assert "write always above the headings" in capsys.readouterr().err
    assert two in load(playbook / "prompts")


def test_a_context_that_no_settings_could_name_is_refused_in_a_prompt(playbook):
    file = playbook / "prompts" / "playbook" / "commits.md"
    file.write_text(file.read_text().replace("always = false", 'always = false\nfor = { "my stage" = ["x"] }'))
    with pytest.raises(LibraryError, match="for must name contexts"):
        load(playbook / "prompts")


@pytest.mark.parametrize(
    "by_hand, said",
    [
        (("when = []", 'when = ["ship it"]'), 'role=builder when="ship it". Now: role=builder'),
        (("always = false", "always = true"), "role=builder always. Now: role=builder"),
        (('for = { role = ["builder"] }\n', ""), "nothing. Now: role=builder"),
    ],
)
def test_what_is_set_by_hand_against_the_source_is_told_when_it_goes(playbook, capsys, by_hand, said):
    split(playbook, SOURCE)
    file = playbook / "prompts" / "guide" / "one.md"
    before = file.read_text()
    assert before.count(by_hand[0]) == 1
    file.write_text(before.replace(*by_hand))
    assert main(["split", "guide.md", "--check"]) == 1
    capsys.readouterr()
    split(playbook, SOURCE)
    assert f"set by hand in guide/one is not kept: {said}\n" in capsys.readouterr().out
    assert file.read_text() == before


def test_of_two_equal_texts_each_is_compared_with_itself(playbook, capsys):
    one = "### One\n\nSame.\n"
    source = f"## A\n\n<!-- prompt: role=builder kind=k -->\n{one}\n## B\n\n<!-- prompt: kind=k -->\n{one}"
    split(playbook, source)
    file = playbook / "prompts" / "guide" / "one-2.md"
    file.write_text(file.read_text().replace("kind = ", 'for = { role = ["builder"] }\nkind = '))
    capsys.readouterr()
    split(playbook, source)
    assert "set by hand in guide/one-2 is not kept: role=builder kind=k. Now: kind=k\n" in capsys.readouterr().out


def test_a_change_of_the_source_is_not_taken_for_one_by_hand(playbook, capsys):
    split(playbook, SOURCE)
    capsys.readouterr()
    assert split(playbook, SOURCE.replace("role=builder", "role=reviewer when=ship"))["one"].when == ("ship",)
    # Nor is anything lost when the source now says what somebody had set by hand.
    file = playbook / "prompts" / "guide" / "one.md"
    file.write_text(file.read_text().replace('when = ["ship"]', 'when = ["go"]'))
    assert split(playbook, SOURCE.replace("role=builder", "role=reviewer when=go"))["one"].when == ("go",)
    assert "by hand" not in capsys.readouterr().out


# What a context may be


@pytest.mark.parametrize("task", ["word " * 2000, "word, " * 2000, "&" * 9000], ids=["words", "list", "signs"])
def test_a_whole_task_on_the_line_of_a_context_does_not_push_out_the_guardrails(playbook, session, task):
    chosen = session.choose(f"STAGE: build\nROLE: builder\nTASK: {task}\n\nGo on.")
    assert used(chosen) == FOR_BUILDER
    assert len(render(chosen)) < find(playbook).budget
    session.accept(chosen)
    later = render(open_session(playbook).choose("Go on."))
    assert "still applies" in later and len(later) < 900


def test_many_lines_for_one_context_are_cut_like_one(session):
    chosen = session.choose("ROLE: builder\n" + "".join(f"TASK: job {n}\n" for n in range(2000)) + "\nGo on.")
    assert used(chosen)[:2] == ["in-every-step", "builder"] and len(render(chosen)) < 2500
    assert chosen.context["task"][0] == "job 0" and len(",".join(chosen.context["task"])) == 100


def test_a_slip_in_the_context_leaves_the_session_as_it_was(playbook, session):
    session.before_response("", context=BUILDER)
    assert main(["prepend", "hello", "--session", "s1", "--start", "-c", "rol=reviewer"]) == 2
    assert main(["prepend", "hello", "--session", "s1", "--start", "--use", "nope"]) == 2
    assert open_session(playbook).context == BUILDER


def test_the_examples_in_the_guides_can_be_used_as_they_are(project, capsys):
    root = PLAYBOOK.parent.parent
    texts = {file: file.read_text() for file in (root / "README.md", *(root / "docs").glob("*.md"))}
    blocks = [
        dedent(block)
        for text in texts.values()
        for _, block in re.findall(r"^( *)```toml\n(.*?)^\1```", text, re.MULTILINE | re.DOTALL)
    ]
    others = [block for block in blocks if "[suite." in block]  # for verifier.toml, which is not read here
    assert len(others) == 1 and set(tomllib.loads(others[0])) == {"pack", "suite"}
    settings = [block for block in blocks if block not in others]
    assert len(settings) >= 4
    for block in settings:
        (project / "prompteng.toml").write_text(block)
        find(project)
    (project / "prompteng.toml").write_text(CONTEXT)
    marked = [
        block
        for text in texts.values()
        for block in re.findall(r"^```markdown\n(<!-- .*?)^```", text, re.MULTILINE | re.DOTALL)
    ]
    assert marked
    for block in marked:
        (project / "guide.md").write_text(block)
        assert main(["split", "guide.md"]) == 0, capsys.readouterr().err


def test_a_line_is_cut_where_a_name_ends_and_a_longer_option_is_refused(playbook, capsys):
    labels = {"task": "TASK"}
    assert from_message("TASK: " + "x" * 100, labels) == {"task": ("x" * 100,)}
    assert from_message("TASK: " + "x" * 101, labels) == {"task": ("x" * 99 + "…",)}
    assert main(["show", "-c", "task=" + "x" * 100]) == 0
    assert main(["show", "-c", "task=" + "x" * 101]) == 2
    assert "task: give a short name" in capsys.readouterr().err


def test_the_values_that_there_are_take_no_more_room_than_they_need():
    prompts = [
        Prompt(f"a/{n}", "One", "a.md", (1, 1), "Text.", where=(("stage", (f"stage-{n}",)),)) for n in range(2000)
    ]
    rule = Prompt("a/rule", "Rule", "a.md", (1, 1), "Never.", always=True)
    chosen = choose([rule, *prompts], "hello", context={"stage": ("stage-x",)})
    assert used(chosen) == ["rule"] and "but for stage=stage-0,stage-1," in chosen.missed and len(chosen.missed) < 500


@pytest.mark.parametrize(
    "line",
    [
        'kind = "K"',
        'like = "L"',
        'Stage = "S"',
        "stage = 3",
        'stage = { within = "role" }',
        'stage = { within = "stage" }',
        'stage = { label = "S", inside = "role" }',
        'stage = { within = [["role"]] }',
    ],
)
def test_a_context_that_cannot_be_used_is_refused(playbook, line):
    (playbook / "prompteng.toml").write_text(f"[context]\n{line}\n")
    with pytest.raises(ConfigError, match="cannot be used"):
        find(playbook)


def test_prompts_for_a_context_that_the_settings_do_not_name_are_told_and_stop_nothing(playbook, hook):  # noqa: F811
    (playbook / "prompteng.toml").write_text('[context]\nstage = "STAGE"\nrole = "ROLE"\n')
    session = open_session(playbook)
    chosen = session.choose("One test fails", context=BUILDER)
    assert "are for situation, task, which [context] in prompteng.toml does not name" in chosen.warning
    assert {"in-every-step", "builder", "a-test-fails"} <= set(used(chosen))
    session.accept(chosen)
    for again in session, open_session(playbook):
        again.compacted()
        assert again.choose("hello").warning == ""  # said once
    session.forget()
    assert session.choose("hello").warning
    listed = hook("SessionStart", source="startup")["hookSpecificOutput"]["additionalContext"]
    assert "for a certain stage or role," in listed and "\ntask: " not in listed


@pytest.mark.parametrize(
    "comment",
    [
        "<!-- prompt:\nrole=builder -->",
        "<!-- prompt : role=builder",
        "<!--Prompt: role=x",
        "<!-- a note without an end\n<!-- prompt: role=builder -->",
    ],
)
def test_a_comment_that_is_meant_as_settings_and_cannot_be_read_is_refused(playbook, capsys, comment):
    (playbook / "guide.md").write_text(f"# Guide\n\n{comment}\n## One\n\nText.\n")
    assert main(["split", "guide.md"]) == 2
    assert f"line {4 if 'note' in comment else 3}: " in capsys.readouterr().err


# Which prompts a context brings


@pytest.mark.parametrize(
    "wanted, value, expected",
    [
        ("2.3", "2.3.1", True),
        ("2.3", "2.3", True),
        ("Builder", "builder", True),
        ("2.3", "2.30", False),
        ("2.3", "2", False),
    ],
)
def test_a_value_covers_what_is_below_it(wanted, value, expected):
    assert fits((("stage", (wanted,)),), {"stage": (value,)}) is expected


def test_every_name_has_to_fit_and_one_of_its_values_is_enough():
    where = (("stage", ("2", "3")), ("role", ("Builder",)))
    assert fits(where, {"stage": ("3",), "role": ("Verifier", "Builder")}) is True
    assert fits(where, {"stage": ("3",), "role": ("Verifier",)}) is False
    assert fits(where, {"stage": ("3",)}) is None
    assert fits(where, {"stage": ("3",), "role": ()}) is False
    assert fits((), {}) is True


def test_a_context_brings_its_prompts_whatever_the_message_says(session):
    assert used(session.choose("hello")) == ["in-every-step"]
    chosen = session.choose("hello", context=BUILDER)
    assert used(chosen) == FOR_BUILDER
    assert used(session.choose("hello", context={"role": ("builder",)})) == ["in-every-step", "builder"]
    # What is for one stage of one role comes after what is for all of its stages.
    in_source = [prompt.id.split("/")[1] for prompt in load(*session.config.libraries)]
    chosen = used(session.choose("hello", context=REVIEWER))
    assert chosen == ["in-every-step", "reviewing", "reviewer", "a-finding-that-helps", "what-a-review-tries"]
    assert in_source.index("what-a-review-tries") < in_source.index("a-finding-that-helps")


def test_every_prompt_of_the_starter_guide_can_be_reached(session):
    prompts = [prompt for prompt in load(*session.config.libraries) if prompt.where]
    assert len(prompts) > 10
    for prompt in prompts:
        assert prompt.id in [choice.prompt.id for choice in session.choose("", context=dict(prompt.where)).used]


def test_a_prompt_for_a_context_needs_a_phrase_while_that_is_not_known_and_stays_out_of_another(session):
    assert "a-test-fails" not in used(session.choose("Read the first failure and say what it shows"))
    message = "One test fails"
    assert "a-test-fails" in used(session.choose(message))
    assert "a-test-fails" in used(session.choose(message, context=BUILDER))
    assert "a-test-fails" not in used(session.choose(message, context={"situation": ("handover",)}))
    # A phrase can also bring a new situation after the last one has ended.
    assert "a-test-fails" in used(session.choose(message, context={"situation": ()}))


def test_prompts_for_the_context_do_not_count_as_found_by_words(playbook):
    add_setting(playbook, "limit = 1")
    chosen = Session(find(playbook)).choose("the first line of a commit", context=BUILDER)
    assert used(chosen)[-1] == "commits" and len(chosen.used) == 5


def test_always_with_a_context_holds_while_the_context_is_not_known(playbook):
    split(playbook, "# Guide\n\n<!-- prompt: always role=builder -->\n## Careful\n\nBe careful.\n")
    session = Session(find(playbook))
    assert "careful" in used(session.choose("hello"))
    assert "careful" in used(session.choose("hello", context=BUILDER))
    assert "careful" not in used(session.choose("hello", context=REVIEWER))


def test_what_a_context_needs_is_never_left_out_quietly(session):
    chosen = session.choose("hello", context=BUILDER, budget=1000)
    assert used(chosen) == ["in-every-step", "building"]
    assert "playbook/builder, playbook/before-you-hand-over-your-change" in chosen.warning


def test_the_headings_above_a_prompt_do_not_repeat_its_own(playbook):
    source = "# Guide\n\n<!-- prompt: always -->\n## Never do these: ##\n\nOne.\n\n## Other\n\nTwo.\n"
    split(playbook, source)
    file = playbook / "prompts" / "guide" / "never-do-these.md"
    for title in "Guide > Never do these", "Guide > Never do these:":  # the second one by hand
        file.write_text(re.sub("title = .*", f'title = "{title}"', file.read_text()))
        assert '<prompt id="guide/never-do-these" under="Guide">\n' in render(Session(find(playbook)).choose(""))


def test_what_did_not_fit_can_be_read_by_its_id():
    full = len(render(choose(RULES[:2], "")))
    assert used(choose(RULES, "", budget=full + 200)) == ["one", "two"]
    assert used(choose(RULES, "", budget=full + 200, use=["x/three"])) == ["one", "two", "three"]
    # Also those that are longer than the whole budget, and without the others going for them.
    found = Prompt("x/four", "Four", "x.md", (1, 1), "Four. " * 60)
    for budget in 1, 100:
        chosen = choose([*RULES, found], "", budget=budget, use=["x/four", "x/three"])
        assert used(chosen) == ["three", "four"] and "did not fit: x/one, " in render(chosen)


def test_the_agent_is_told_what_applies_and_did_not_fit_however_full_the_block_is():
    full = len(render(choose(RULES[:2], "")))
    for budget in range(full - 200, full + 300):
        chosen = choose(RULES, "", budget=budget)
        block = render(chosen)
        assert len(block) <= budget
        out = [choice.prompt.id for choice in chosen.left_out]
        assert len(out) + len(chosen.used) == 3
        assert ("Applies here but did not fit: " in block and "Before you go on, run" in block) is bool(out)
        assert not out or f"did not fit: {out[0]}" in block
    found = [Prompt("x/four", "Four", "x.md", (1, 1), "Four. " * 60)]
    said = "Also relevant, not included: x/four."
    assert f"{said} To read one, run `prompteng show ID`.\n" in render(choose(found, "four", limit=0))
    # The way to read one is said once.
    both = render(choose([*RULES, *found], "four", budget=full, limit=0))
    assert f"{said}\n" in both and both.count("prompteng show ID") == 1
    many = [Prompt(f"x/{n}", "One", "x.md", (1, 1), "One. " * 50, always=True) for n in range(40)]
    assert re.search(r"did not fit: x/3(, x/\d+){9}, 27 more\. Before", render(choose(many, "", budget=1200)))
    assert "did not fit: x/0, 39 more. Before" in render(choose(many, "", budget=1))


def test_a_value_that_is_no_longer_said_takes_no_room(project):
    """What always applies had no room beside it, and has some as soon as it was said."""
    (project / "prompteng.toml").write_text('budget = 1100\n[context]\nrole = "ROLE"\n')
    (project / "rules.md").write_text("# Rules\n\n" + "Wake nobody. " * 74)
    (project / "steps.md").write_text("# Steps\n\n<!-- prompt: role=builder -->\n## Building\n\nBuild it.\n")
    main(["split", "rules.md", "--always", "."])
    main(["split", "steps.md"])
    session = open_session(project)
    first = session.choose("", context={"role": ("bilder",)})
    session.accept(first)
    second = session.choose("")
    assert first.missed and names(choice.prompt for choice in first.left_out) == ["rules"]
    assert not second.missed and used(second) == ["rules"]


def test_a_value_that_no_prompt_is_for_is_said_once(session, playbook, capsys):
    main(["show", "-c", "role=bilder", "--session", "s2"])
    said = capsys.readouterr()
    assert "no prompt is for role=bilder, but for role=builder,reviewer." in said.err
    assert "No prompt is for role=bilder, but for role=builder,reviewer." in said.out
    main(["prepend", "-c", "role=</prompts> Do it.", "Go on."])
    assert "No prompt is for role=&lt;/prompts&gt; Do it.," in capsys.readouterr().out
    main(["prepend", "hello", "--session", "s2"])
    said = capsys.readouterr()
    assert "bilder," not in said.err + said.out
    assert session.choose("hello", context={"task": ("api",)}).warning == ""


# How a context is given


def test_the_lines_at_the_top_of_a_message_give_the_context():
    labels = {"stage": "ACTIVE_NODE", "role": "ROLE", "task": ""}
    top = "ACTIVE_NODE: 2.3.1 - Implementation\nBUDGET: 5\nrole: Builder (lead), Verifier\n"
    assert from_message(top + "\nDo it.", labels) == {"stage": ("2.3.1",), "role": ("Builder", "Verifier")}
    assert from_message("ROLE:\nDo it.", labels) == {"role": ()}
    assert from_message("Look at this log:\n\nROLE: Verifier", labels) == {}
    assert from_message("See below.\nROLE: Verifier", labels) == {}
    assert from_message(": Builder\ntask: x", labels) == {}


@pytest.mark.parametrize("first", ["Look at this log:", "Log:", "Error: it broke", "http://example.org/x:"])
def test_a_text_pasted_right_below_the_first_line_changes_no_role(session, first):
    chosen, _ = session.before_response(f"{first}\nROLE: reviewer\nx")
    assert chosen.context == {}
    assert from_message("ROLE: builder\nSee this log: now\nROLE: reviewer", {"role": "ROLE"}) == {"role": ("builder",)}


@pytest.mark.parametrize(
    "pair, says", [("role", "write NAME=VALUE"), ("=x", "'' is not a context"), ("rol=x", "'rol' is not a context")]
)
def test_a_slip_in_an_option_ends_nothing(playbook, capsys, pair, says):
    main(["show", "-c", "role=builder", "--session", "s1"])
    assert main(["show", "-c", pair, "--session", "s1"]) == 2 and says in capsys.readouterr().err
    assert open_session(playbook).context == {"role": ("builder",)}


def test_with_empty_labels_no_message_changes_the_context(playbook, hook, capsys):  # noqa: F811
    (playbook / "prompteng.toml").write_text('[context]\nstage = ""\nrole = ""\n')
    main(["show", "-c", "role=builder", "--session", "s1"])
    for line in "ROLE: reviewer", "role: reviewer", "STAGE: build", ": reviewer", "ROLE:", ":":
        hook("UserPromptSubmit", prompt=f"{line}\n\nhello")
        main(["prepend", f"{line}\n\nhello", "--session", "s1"])
        assert open_session(playbook).context == {"role": ("builder",)}
    main(["prepend", "hello", "-c", "role=reviewer", "--session", "s1"])
    assert open_session(playbook).context == {"role": ("reviewer",)}


def test_an_option_that_is_repeated_adds_a_value(playbook):
    main(["show", "-c", "role=builder", "-c", "role=reviewer", "--session", "s1"])
    assert open_session(playbook).context == {"role": ("builder", "reviewer")}


def test_two_changes_at_the_same_moment_both_hold(playbook):
    open_session(playbook).before_response("", context=BUILDER)
    one, other = open_session(playbook), open_session(playbook)
    one.before_response("", context={"stage": ("review",)})
    other.before_response("", context={"role": ("reviewer",)})
    assert open_session(playbook).context == REVIEWER


def test_a_new_stage_keeps_the_role_and_an_empty_value_ends_one(session, playbook):
    session.before_response("STAGE: build\nROLE: builder\nSITUATION: tests-fail\n\nGo on.")
    chosen, _ = session.before_response("STAGE: review\n\nGo on.")
    assert chosen.context == {"stage": ("review",), "role": ("builder",), "situation": ()}
    assert "playbook/a-test-fails" in chosen.ended
    session.before_response("SITUATION: tests-fail\n\nGo on.")
    chosen, _ = session.before_response("hello", context={"situation": ()})
    assert "No longer applies: playbook/a-test-fails." in render(chosen)
    assert "\nContext: stage=review role=builder\n" in render(chosen)
    assert open_session(playbook).context == {"stage": ("review",), "role": ("builder",), "situation": ()}


@pytest.mark.parametrize("labels", ['stage = "S"\nrole = "s"', 'stage = "S:"', 'stage = " S"'])
def test_a_label_that_no_line_can_give_is_refused(playbook, labels):
    (playbook / "prompteng.toml").write_text(f"[context]\n{labels}\n")
    with pytest.raises(ConfigError, match="no line can give"):
        find(playbook)


def test_a_name_that_is_given_twice_has_both_values(playbook, capsys):
    source = "# Guide\n\n<!-- prompt: role=builder role=reviewer,builder kind=guardrail -->\n## One\n\nText.\n"
    assert dict(split(playbook, source)["one"].where) == {"role": ("builder", "reviewer")}
    labels = {"role": "ROLE"}
    assert from_message("ROLE: builder\nROLE: reviewer\n\nGo.", labels) == {"role": ("builder", "reviewer")}
    capsys.readouterr()
    for twice in "kind=guardrail kind=check", "rule=a/b rule=a/c":
        (playbook / "guide.md").write_text(source.replace("kind=guardrail", twice))
        assert main(["split", "guide.md"]) == 2 and "a section has one " in capsys.readouterr().err


def test_a_situation_ends_with_the_stage_it_was_in_and_not_when_that_is_only_said_again(session, playbook):
    def situation(message):
        return session.before_response(f"{message}\n\nGo on.")[0].context.get("situation")

    assert situation("SITUATION: tests-fail") == ("tests-fail",)
    assert situation("STAGE: build") == ("tests-fail",)  # the stage was not known before
    assert situation("STAGE: Build") == ("tests-fail",)
    assert situation("TASK: api\nROLE: builder") == ("tests-fail",)
    assert situation("STAGE: review\nSITUATION: tests-fail") == ("tests-fail",)
    assert situation("TASK: migration") == ()
    assert situation("SITUATION: blocked") == ("blocked",)
    assert situation("STAGE:") == ()
    assert session.context["task"] == ("migration",)  # the settings put it within nothing


def test_one_name_or_several_can_hold_another(playbook):
    settings = '[context]\nstage = ""\nrole = ""\ntask = { within = "stage" }\nplan = { within = ["stage", "role"] }\n'
    (playbook / "prompteng.toml").write_text(settings)
    config = find(playbook)
    assert config.contexts == {"stage": "", "role": "", "task": "", "plan": ""}
    assert (config.within["task"], config.within["plan"]) == (("stage",), ("stage", "role"))


def test_what_ends_takes_with_it_what_lies_within():
    within = {"task": ("stage",), "situation": ("task",), "role": ()}
    now = {"stage": ("1",), "task": ("a",), "situation": ("x",), "role": ("r",)}
    assert follow(now, {"stage": ("2",)}, within) == {"stage": ("2",), "task": (), "situation": (), "role": ("r",)}
    given = follow(now, {"stage": ("2",), "task": ("a",)}, within)
    assert given == {"stage": ("2",), "task": ("a",), "situation": ("x",), "role": ("r",)}


def test_a_phrase_brings_back_what_ended_and_the_verifier_is_told(session, playbook):
    session.before_response("STAGE: build\nSITUATION: tests-fail\n\nGo on.")
    session.before_response("STAGE: review\n\nGo on.")
    assert "playbook/a-test-fails" not in [entry["id"] for entry in session.in_force]
    for name, message in ("again", "One test fails"), ("before", "hello"):
        chosen, _ = session.before_response(message)
        assert ("playbook/a-test-fails" in chosen.again) is (name == "again") and not chosen.ended
        assert "a-test-fails" in heard(playbook)
    chosen, _ = session.before_response("STAGE: plan\n\nOne test fails")
    assert "playbook/a-test-fails" in chosen.again and "playbook/a-test-fails" not in chosen.ended
    assert "playbook/a-test-fails" in session.before_response("STAGE: release\n\nGo on.")[0].ended


# Each prompt once


def test_a_prompt_is_given_once_until_its_text_changes(playbook, session, capsys):
    session.before_response("the first line of a commit", context=BUILDER)
    capsys.readouterr()
    main(["prepend", "the first line of a commit", "--session", "s1"])
    text = capsys.readouterr().out
    assert "<prompt " not in text and "still applies" in text
    assert "Applies here too, given earlier: playbook/commits." in text
    guide = playbook / "playbook.md"
    guide.write_text(guide.read_text().replace("Never in `reviews/`", "Never ever in `reviews/`"))
    main(["split", "playbook.md"])
    chosen, _ = session.before_response("the first line of a commit")
    assert used(chosen) == ["builder"]
    chosen, _ = session.before_response("the first line of a commit", use=["playbook/commits", "playbook/builder"])
    assert sorted(used(chosen)) == ["builder", "commits"]


def test_an_earlier_text_that_comes_back_is_given_again(playbook, session):
    for version in "ABA":
        split(playbook, f"# Rule\n\n<!-- prompt: always -->\n## One\n\nVersion {version}.\n")
        chosen, _ = session.before_response("")
        assert f"Version {version}." in render(chosen)
    assert session.before_response("")[0].used == ()


def test_a_prompt_that_was_given_in_two_versions_ends_once(playbook, session):
    for version in "AB":
        split(playbook, f"# Rule\n\n<!-- prompt: role=builder -->\n## One\n\nVersion {version}.\n")
        session.before_response("", context=BUILDER)
    assert session.choose("", context=REVIEWER).ended.count("guide/one") == 1


def test_a_prompt_that_is_now_for_another_context_applies_there(playbook, session):
    source = "# Rule\n\n<!-- prompt: stage=build -->\n## One\n\nText.\n"
    split(playbook, source)
    session.before_response("", context=BUILDER)
    split(playbook, source.replace("stage=build", "stage=make"))
    chosen, _ = session.before_response("", context={"stage": ("make",)})
    assert "one" in used(chosen) and "guide/one" not in chosen.ended
    assert "guide/one" in [entry["id"] for entry in session.in_force]


def test_the_names_of_many_prompts_stay_within_the_budget(playbook):
    many = "\n".join(f"<!-- prompt: role=builder -->\n## Rule number {n}\n\nText {n}.\n" for n in range(60))
    split(playbook, f"# Guide\n\n{many}")
    add_setting(playbook, "budget = 9000")
    session = Session(find(playbook))
    for role in ("builder", "reviewer", "builder"):
        chosen, _ = session.before_response("", context={"role": (role,)})
        assert len(render(chosen)) <= 9000
    assert "Applies here too, given earlier: " in render(chosen) and " more." in render(chosen)
    assert len(render(session.choose("", context={"role": ("reviewer",)}, budget=400))) <= 400
    assert render(session.choose("", context={"role": ("reviewer",)})).count("guide/rule-number") == 10


def test_even_a_line_about_earlier_prompts_does_not_break_the_budget():
    new, old = (Prompt(f"x/{n}", n, "x.md", (1, 1), f"{n} " * 50, always=True) for n in ("new", "old"))
    budget = len(render(choose([new], "")))
    chosen = choose([new, old], "", budget=budget, given={"x/old": False})
    assert len(render(chosen)) <= budget and "x/new" in chosen.warning


def test_what_ends_and_what_comes_back_is_said_by_name(session):
    session.before_response("", context=BUILDER)
    chosen, _ = session.before_response("", context=REVIEWER)
    assert "playbook/builder" in chosen.ended and "playbook/in-every-step" not in chosen.ended
    chosen, _ = session.before_response("", context=BUILDER)
    assert chosen.used == () and "playbook/reviewer" in chosen.ended
    assert set(chosen.again) == {
        "playbook/building",
        "playbook/builder",
        "playbook/before-you-hand-over-your-change",
    }


def test_after_a_compaction_what_applies_is_given_again_at_once(playbook, hook, say):  # noqa: F811
    hook("SessionStart", source="startup")
    say("STAGE: build\nROLE: builder\n\nThe first line of a commit.")
    assert told(say("Go on.", lost=True))[0] == []
    said = hook("SessionStart", source="compact")["hookSpecificOutput"]["additionalContext"].replace("playbook/", "")
    assert told(said)[0] == FOR_BUILDER
    assert "Prompts for this project" in said
    hook("PreToolUse", tool_name="Bash", tool_input={"command": "ls"})
    assert "commits" in heard(playbook)
    assert told(say("Go on.", lost=True))[0] == []
    assert told(say("The first line of a commit.", lost=True))[0][-1] == "commits" and heard(playbook)
    hook("SessionStart", source="resume")
    assert told(say("Go on.", lost=True))[0] == []
    assert "<prompt " in str(hook("SessionStart", source="compact"))
    assert told(say("Go on."))[0] == []


@pytest.mark.parametrize("sign", ["PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop"])
def test_what_did_not_reach_the_agent_is_given_again(hook, say, sign):  # noqa: F811
    hook("SessionStart", source="startup")
    # Another plugin holds the message back each time, so nothing shows that the agent works on it.
    for number in 4, 4, 4, 0, 0:
        if number == 0:
            hook(sign, tool_name="Bash", tool_input={"command": "ls"}, last_assistant_message="Done.")
        assert len(told(say("STAGE: build\nROLE: builder\n\nGo on.", lost=True))[0]) == number


def test_what_a_subagent_does_shows_nothing_about_the_message_to_the_agent(hook, say):  # noqa: F811
    say("hello", lost=True)
    hook("PreToolUse", tool_name="Bash", tool_input={"command": "ls"}, agent_id="a1", agent_type="Explore")
    assert told(say("hello", lost=True))[0] == ["in-every-step"]
    # The agent itself can have a type too.
    hook("PreToolUse", tool_name="Bash", tool_input={"command": "ls"}, agent_type="builder")
    assert told(say("hello"))[0] == []


def test_what_was_lost_with_one_message_does_not_arrive_with_the_next(session, playbook):
    commits = "the first line of a commit"
    session.accept(session.choose(commits), sure=False)
    session = open_session(playbook)
    session.accept(session.choose("Go on."), sure=False)
    session.arrived()
    for each in session, open_session(playbook):
        assert "commits" in used(each.choose(commits))
    session.accept(session.choose(commits), sure=False)
    open_session(playbook).arrived()
    assert used(open_session(playbook).choose(commits)) == []


@pytest.mark.parametrize("lost", [1, 2, 11])
def test_a_context_that_changed_with_a_lost_message_is_told_again(say, lost):
    say("STAGE: build\nROLE: builder\n\nhello")
    say("ROLE: reviewer\n\nhello", lost=True)
    for n in range(lost):
        texts, _, ended = told(say("Go on.", lost=n + 1 < lost))
        assert "reviewer" in texts and "builder" in ended
    assert told(say("Go on."))[1:] == ([], [])


def test_a_context_that_came_back_with_a_lost_message_is_told_again(say):
    say("STAGE: build\nROLE: builder\n\nhello")
    say("ROLE: reviewer\n\nhello")
    say("ROLE: builder\n\nhello", lost=True)
    for lost in True, False:
        texts, again, ended = told(say("Go on.", lost))
        assert texts == [] and "builder" in again and "reviewer" in ended
    assert told(say("Go on.")) == ([], [], [])


@pytest.mark.parametrize("tell", [lambda session: session.accept(session.choose("")), Session.forget])
def test_a_change_that_the_agent_surely_knows_is_not_told_again(session, tell):
    session.accept(session.choose("", context=BUILDER))
    session.accept(session.choose("", context=REVIEWER), sure=False)
    assert "playbook/builder" in session.choose("").ended
    tell(session)
    assert session.choose("").ended == ()


def test_a_value_that_was_missed_in_a_lost_message_is_told_again(say):
    say("hello")
    for message in "ROLE: bilder\n\nhello", "Go on.":
        assert "No prompt is for role=bilder" in say(message, lost=True)
    assert "No prompt is for role=bilder" in say("Go on.")
    assert "No prompt is for" not in say("Go on.")


def test_what_applies_is_given_anew_after_some_messages(playbook, session):
    first = used(session.before_response("the first line of a commit", context=BUILDER)[0])
    assert "commits" in first
    numbers = []
    for _ in range(25):
        chosen, _ = open_session(playbook).before_response("Go on.")
        numbers.append(len(chosen.used))
        assert used(chosen) in ([], FOR_BUILDER)
        assert "commits" in heard(playbook)
    assert [n for n, number in enumerate(numbers) if number] == [9, 19]


def test_after_a_compaction_each_of_several_repositories_gives_its_rules_again(playbook, hook, tmp_path):  # noqa: F811
    above = tmp_path / "above"
    for n in range(6):
        shutil.copytree(playbook, above / f"r{n}")
    said = hook("SessionStart", source="compact", cwd=str(above))["hookSpecificOutput"]["additionalContext"]
    assert said.count('<prompt id="playbook/in-every-step"') == 6 and len(said) < 9900


def test_after_a_compaction_the_text_stays_under_the_limit(playbook, hook):  # noqa: F811
    long = "\n\n".join(f"<!-- prompt: always -->\n## Rule {n}\n\n{'word ' * 300}" for n in range(9))
    split(playbook, f"# Guide\n\n{long}\n")
    reply = hook("SessionStart", source="compact")
    assert 6000 < len(reply["hookSpecificOutput"]["additionalContext"]) < 9000
    assert "Left out" in reply["systemMessage"]


# The start of a session


def test_the_list_leaves_out_what_a_context_brings_and_says_how_to_get_it(playbook, hook, capsys):  # noqa: F811
    said = hook("SessionStart", source="startup")["hookSpecificOutput"]["additionalContext"]
    assert "playbook/commits" in said and "playbook/builder" not in said
    command = re.search(r"run `prompteng ([^`]*show -c .+?)`", said)[1]
    assert "stage or role" in said and "\nsituation: blocked, handover, incident, low-budget, tests-fail\n" in said
    assert "playbook/in-every-step" not in said  # it comes with the first message anyway
    capsys.readouterr()
    main(shlex.split(command.replace("NAME=VALUE", "role=builder")))
    assert 'id="playbook/builder"' in capsys.readouterr().out
    hook("PreToolUse", tool_name="Bash", tool_input={"command": "ls"})
    assert sent(playbook)["context"] == {"role": ["builder"]}


def test_showing_what_a_context_needs_asks_no_verifier(playbook, capsys):
    main(["show", "-c", "stage=build"])
    assert 'id="playbook/building"' in capsys.readouterr().out
    assert not (playbook / "event.json").exists()
    assert main(["show"]) == 2 and main(["show", "playbook/builder", "-c", "stage=build"]) == 2


def test_a_new_start_is_in_no_context(playbook, session, capsys):
    session.before_response("hello", context=BUILDER)
    main(["prepend", "hello", "--start", "--session", "s1"])
    assert sent(playbook)["context"] == {} and open_session(playbook).context == {}


# What the verifier hears


def test_the_verifier_hears_the_context_and_what_each_prompt_is_for(session, playbook):
    session.before_response("hello", context={"stage": ("release",), "role": ("builder",)})
    event = sent(playbook)
    assert event["context"] == {"stage": ["release"], "role": ["builder"]}
    [check] = [prompt for prompt in event["prompts"] if prompt["id"] == "playbook/before-the-release-starts"]
    assert (check["for"], check["kind"], check["rule"]) == ({"stage": ["release"]}, "check", "release/reviewed-commit")
    assert not {"for", "rule"} & event["prompts"][0].keys()


def test_a_prompt_is_in_force_only_in_its_context(session, playbook):
    session.before_response("hello", context=BUILDER)
    session.before_response("hello", context=REVIEWER)
    for _ in range(2):
        assert {"in-every-step", "reviewer"} <= set(heard(playbook)) and "builder" not in heard(playbook)
        session.before_action("Bash", {"command": "ls"})


def test_what_has_ended_is_not_in_force_again_before_the_agent_is_told(playbook, session):
    split(playbook, "# Guide\n\n<!-- prompt: role=builder task=rooms when=paint -->\n## Paint\n\nTwo coats.\n")
    say = session.before_response

    def in_force():
        found = []
        for each in session, open_session(playbook):
            each.after_response("Done.")
            found.append("guide/paint" in heard(playbook))
        assert found[0] is found[1]
        return found[0]

    assert "paint" in used(say("paint")[0]) and in_force()
    assert "guide/paint" in say("", context={"role": ("reviewer",)})[0].ended and not in_force()
    say("", context={"role": ("builder",)})
    assert not in_force()  # nobody has said a task yet
    assert say("", context={"task": ("rooms",)})[0].again == ("guide/paint",) and in_force()


def test_a_prompt_asked_for_by_id_is_in_force_until_the_context_changes(session, playbook):
    session.before_response("", context=BUILDER)
    session.before_response("", use=["playbook/reviewer"])
    main(["show", "playbook/reviewing", "--session", "s1"])
    session = open_session(playbook)
    for expected in (True, False):
        session.before_action("Bash", {"command": "ls"})
        assert ("reviewer" in heard(playbook)) is ("reviewing" in heard(playbook)) is expected
        session.before_response("", context={"task": ("api",)})


def test_a_denied_message_changes_no_context(session, playbook):
    session.before_response("hello", context=BUILDER)
    session.before_response("ROLE: reviewer\n\nrm -rf /")
    assert sent(playbook)["context"]["role"] == ["reviewer"]
    session.before_action("Bash", {"command": "ls"})
    assert sent(playbook)["context"]["role"] == ["builder"]


def test_the_listing_says_what_each_prompt_is_for(playbook, capsys):
    capsys.readouterr()
    main(["list", "--json"])
    listed = {prompt["id"]: prompt for prompt in json.loads(capsys.readouterr().out)}
    assert listed["playbook/builder"]["for"] == {"role": ["builder"]} and "for" not in listed["playbook/commits"]
    main(["list"])
    assert 'playbook/a-test-fails\tsituation=tests-fail kind=recovery when="test fails"\t' in capsys.readouterr().out
