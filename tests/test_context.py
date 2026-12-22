"""Prompts by context, with the starter guide in examples/playbook as the source."""

import json
import re
import shlex
import shutil
from pathlib import Path

import pytest
from conftest import sent
from test_claude_code import hook  # noqa: F401

from prompteng.choose import render
from prompteng.cli import main
from prompteng.config import ConfigError, find
from prompteng.context import fits, from_message
from prompteng.library import load
from prompteng.session import Session

PLAYBOOK = Path(__file__).parent.parent / "examples" / "playbook"
CONTEXT = '[context]\nstage = "STAGE"\nrole = "ROLE"\ntask = "TASK"\nsituation = "SITUATION"\n'
BUILDER = {"stage": ("build",), "role": ("builder",)}
REVIEWER = {"stage": ("review",), "role": ("reviewer",)}


@pytest.fixture
def playbook(project):
    """The project of the other tests, with the contexts and the prompts of the starter guide."""
    shutil.copy(PLAYBOOK / "playbook.md", project)
    with (project / "prompteng.toml").open("a") as file:
        file.write(CONTEXT)
    assert main(["split", "playbook.md"]) == 0
    return project


@pytest.fixture
def session(playbook):
    return Session(find(playbook), "s1")


def names(prompts):
    return [prompt.id.split("/")[1] for prompt in prompts]


def used(chosen):
    return names(choice.prompt for choice in chosen.used)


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


def test_a_source_that_has_settings_decides_them_all(playbook):
    file = playbook / "prompts" / "playbook" / "commits.md"
    file.write_text(file.read_text().replace("always = false", "always = true"))
    guide = playbook / "playbook.md"
    guide.write_text(guide.read_text().replace("<!-- prompt: always kind", "<!-- prompt: kind"))
    assert main(["split", "playbook.md"]) == 0
    assert not [prompt.id for prompt in load(playbook / "prompts") if prompt.always]


@pytest.mark.parametrize("line", ['kind = "K"', 'Stage = "S"', "stage = 3"])
def test_a_context_that_cannot_be_used_is_refused(playbook, line):
    (playbook / "prompteng.toml").write_text(f"[context]\n{line}\n")
    with pytest.raises(ConfigError, match="cannot be used"):
        find(playbook)


def test_prompts_for_a_context_that_the_settings_do_not_name_are_told(playbook, session):
    (playbook / "prompteng.toml").write_text('[context]\nstage = "STAGE"\nrole = "ROLE"\n')
    with pytest.raises(ConfigError, match="does not name situation, task"):
        Session(find(playbook)).choose("hello")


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
    assert used(chosen) == ["in-every-step", "building", "builder", "before-you-hand-over-your-change"]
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
    assert "a-test-fails" not in used(session.choose(message, context={"situation": ()}))


def test_prompts_for_the_context_do_not_count_as_found_by_words(playbook):
    with (playbook / "prompteng.toml").open("r+") as file:
        text = file.read()
        file.seek(0)
        file.write("limit = 1\n" + text)
    chosen = Session(find(playbook)).choose("the first line of a commit", context=BUILDER)
    assert used(chosen)[-1] == "commits" and len(chosen.used) == 5


def test_always_with_a_context_holds_while_the_context_is_not_known(playbook):
    split(playbook, "# Guide\n\n<!-- prompt: always role=builder -->\n## Careful\n\nBe careful.\n")
    session = Session(find(playbook))
    assert "careful" in used(session.choose("hello"))
    assert "careful" in used(session.choose("hello", context=BUILDER))
    assert "careful" not in used(session.choose("hello", context=REVIEWER))


def test_what_a_context_needs_is_never_left_out_quietly(session):
    chosen = session.choose("hello", context=BUILDER, budget=900)
    assert used(chosen) == ["in-every-step", "building"]
    assert "playbook/builder, playbook/before-you-hand-over-your-change" in chosen.warning


def test_a_value_that_no_prompt_is_for_is_said_once(session, playbook, capsys):
    main(["show", "-c", "role=bilder", "--session", "s2"])
    said = capsys.readouterr()
    assert "no prompt is for role=bilder, but for role=builder,reviewer." in said.err
    assert "No prompt is for role=bilder, but for role=builder,reviewer." in said.out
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


def test_a_new_stage_keeps_the_role_and_an_empty_value_ends_one(session, playbook):
    session.before_response("STAGE: build\nROLE: builder\nSITUATION: tests-fail\n\nGo on.")
    chosen, _ = session.before_response("STAGE: review\n\nGo on.")
    assert chosen.context == {"stage": ("review",), "role": ("builder",), "situation": ("tests-fail",)}
    chosen, _ = session.before_response("hello", context={"situation": ()})
    assert "No longer applies: playbook/a-test-fails." in render(chosen)
    assert '<prompts context="stage=review role=builder">' in render(chosen)
    assert Session(find(playbook), "s1").context == {"stage": ("review",), "role": ("builder",), "situation": ()}


def test_an_undeclared_name_is_refused(playbook, capsys):
    assert main(["prepend", "-c", "rol=builder", "hello"]) == 2
    assert "'rol' is not a context of this project" in capsys.readouterr().err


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
    chosen, _ = session.before_response("the first line of a commit", use=["playbook/commits"])
    assert used(chosen) == ["commits"]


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


def test_after_a_compaction_what_applies_is_given_again_at_once(playbook, hook):  # noqa: F811
    hook("SessionStart", source="startup")
    hook("UserPromptSubmit", prompt="STAGE: build\nROLE: builder\n\nThe first line of a commit.")
    assert "<prompt " not in str(hook("UserPromptSubmit", prompt="Go on."))
    said = hook("SessionStart", source="compact")["hookSpecificOutput"]["additionalContext"]
    given = re.findall(r'<prompt id="playbook/(.+?)"', said)
    assert given == ["in-every-step", "building", "builder", "before-you-hand-over-your-change"]
    assert "Prompts for this project" in said
    hook("PreToolUse", tool_name="Bash", tool_input={"command": "ls"})
    assert "playbook/commits" in str(sent(playbook)["prompts"])
    assert "<prompt " not in str(hook("UserPromptSubmit", prompt="Go on."))
    assert 'id="playbook/commits"' in str(hook("UserPromptSubmit", prompt="The first line of a commit."))
    heard = [prompt["id"] for prompt in sent(playbook)["prompts"]]
    assert len(heard) == len(set(heard))
    hook("SessionStart", source="resume")
    assert "<prompt " not in str(hook("UserPromptSubmit", prompt="Go on."))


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
    assert sent(playbook)["context"] == {} and Session(find(playbook), "s1").context == {}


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
        heard = [prompt["id"] for prompt in sent(playbook)["prompts"]]
        assert "playbook/reviewer" in heard and "playbook/builder" not in heard
        assert len(heard) == len(set(heard)) and "playbook/in-every-step" in heard
        session.before_action("Bash", {"command": "ls"})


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
