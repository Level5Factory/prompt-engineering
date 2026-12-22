import random
import re
import shutil

import pytest

from prompteng.choose import _holds
from prompteng.cli import main
from prompteng.library import LibraryError, holds_prompts, load, load_file
from prompteng.split import split_text


def lost(text, prompts):
    """Lines of the source that no prompt holds and no title names."""
    kept = {number for prompt in prompts for number in range(prompt.lines[0], prompt.lines[1] + 1)}
    titles = {part for prompt in prompts for part in prompt.title.split(" > ")}
    return [
        line
        for number, line in enumerate(text.splitlines(), 1)
        if number not in kept and line.strip() and line.lstrip("# ").strip() not in titles
    ]


def generated(seed):
    """A made-up instruction file with every kind of block, in random order."""
    pick = random.Random(seed)
    blocks = ["# Head {n}", "## Part {n}", "### Detail {n}", "Plain words {n}.", "**Label {n}.** Do it.", "Do these:"]
    blocks += ["- item {n}\n  more of it\n- next {n}", "1. first {n}\n2. second", "| a | b |\n|---|---|\n| {n} | 2 |"]
    blocks += [
        "- **Topic {n}.** Do it.\n  - **Inner {n}:** more\n  - **Next {n}** again\n\n  Rest of it.\n- **Two {n}.** x"
    ]
    blocks += ["- **Only {n}.** Do it.\n  1. **step** one\n  2. **step** two\n\n  ```\n  - **no item**\n  ```\n- plain"]
    blocks += ["```sh\n# not a heading {n}\n\n- not an item\n```", "~~~\n```\n# inside {n}\n~~~", "\n\n"]
    return "\n\n".join(pick.choice(blocks).format(n=n) for n in range(pick.randint(1, 40)))


@pytest.mark.parametrize("seed", range(200))
def test_no_line_is_lost_repeated_or_changed(seed):
    text = generated(seed)
    for limit in (1, 40, 200, 5000):
        prompts = split_text(text, "x", "x.md", limit)
        assert not lost(text, prompts)
        numbers = [n for prompt in prompts for n in range(prompt.lines[0], prompt.lines[1] + 1)]
        assert numbers == sorted(set(numbers))
        assert len({prompt.id for prompt in prompts}) == len(prompts)
        for prompt in prompts:
            assert prompt.body == "\n".join(text.splitlines()[prompt.lines[0] - 1 : prompt.lines[1]])


def test_a_code_block_is_never_cut_and_its_comments_are_no_headings():
    text = "## Run\n\nDo this:\n\n```sh\n# a comment\n\nmake\n```\n\n## Next\n\nRest."
    prompts = split_text(text, "x", "x.md", 10)
    assert [prompt.title for prompt in prompts] == ["Run", "Next"]
    assert "make\n```" in prompts[0].body


def test_a_section_stays_whole_while_it_fits_and_is_divided_by_topic_when_it_does_not(project):
    text = (project / "handbook.md").read_text()
    whole = [prompt.title.split(" > ")[-1] for prompt in split_text(text, "h", "handbook.md", 700)]
    small = [prompt.title.split(" > ")[-1] for prompt in split_text(text, "h", "handbook.md", 400)]
    assert "Git" in whole and "Branches" not in whole
    assert "Git" not in small and {"Branches", "Commits", "Pull requests"} <= set(small)


LONG = " Words that fill the item." * 6


def titles(text, limit):
    return [prompt.title for prompt in split_text(text, "x", "x.md", limit)]


def test_labelled_list_items_become_prompts_with_their_own_titles():
    text = f"## Rules\n\nRead these.\n\n- **Claims.**{LONG}\n- **Reviews,** always.{LONG}\n\nThat is all."
    assert titles(text, 300) == ["Rules", "Rules > Claims", "Rules > Reviews", "Rules"]
    inner = f"- **Privacy.** In short:\n  - **Names**{LONG}\n  - **Places**{LONG}\n\n  Ask when in doubt.\n- **Tone.**{LONG}"
    assert titles(inner, 200) == [
        "Privacy",
        "Privacy > In short: > Names",
        "Privacy > In short: > Places",
        "Privacy",
        "Tone",
    ]


@pytest.mark.parametrize(
    "items",
    [
        "\n".join(f"- **name{n}**: a word" for n in range(40)),
        f"- **One.**{LONG}\n- no label{LONG}\n- **Three.**{LONG}",
        f"- The steps\n  1. **First**{LONG}\n  2. **Second**{LONG}",
    ],
    ids=["a list of names", "not all have a label", "steps inside an item"],
)
def test_a_list_that_is_read_together_is_not_divided_by_label(items):
    assert set(titles(f"## Fields\n\n{items}", 350)) == {"Fields"}


def test_a_list_item_too_large_for_a_prompt_is_divided_at_the_items_inside_it():
    text = "## Rules\n\n- Do these:\n" + "\n".join(f"  - part {n}{LONG}" for n in range(20))
    prompts = split_text(text, "x", "x.md", 500)
    assert len(prompts) > 5 and max(len(prompt.body) for prompt in prompts) <= 500
    assert not lost(text, prompts)


@pytest.mark.parametrize("label", ["**Way {}.**", "Way {}"], ids=["labelled", "plain"])
def test_the_words_that_introduce_a_list_go_with_every_part_of_it(label):
    items = "\n".join(f"- {label.format(n)}{LONG}" for n in range(4))
    text = f"## Git\n\nBe calm.\n\nWhatever happens,\nnever do these:\n\n{items}\n\nAsk in doubt."
    prompts = split_text(text, "x", "x.md", 260)
    parts = [prompt for prompt in prompts if "Words that fill" in prompt.body]
    assert len(parts) == 4
    for prompt in parts:
        assert "Whatever happens, never do these:" in prompt.title or "never do these:" in prompt.body
    assert "never" not in prompts[-1].title and prompts[-1].body == "Ask in doubt."


def test_the_words_around_a_list_inside_a_list_go_with_its_parts_too():
    text = "Never do these:\n\n- Without asking:\n" + "\n".join(f"  - part {n}{LONG}" for n in range(3))
    assert titles(text, 200)[-1] == "Never do these: > Without asking:"


@pytest.mark.parametrize(
    "words, title",
    [
        ("You must **never do these:**", "You must never do these:"),
        ("*Never do these:*", "Never do these:"),
        ("Never do these:\n\n<!-- a note -->", "Never do these:"),
        ("**Never do these**:", "Never do these"),
    ],
)
def test_an_introduction_is_known_however_it_is_written(words, title):
    items = f"- **Push.**{LONG}\n- **Tag.**{LONG}"
    assert titles(f"## Rules\n\n{words}\n\n{items}", 200)[-1] == f"Rules > {title} > Tag"


def test_a_long_introduction_gives_its_last_sentences():
    story = f"It was so{' and so' * 40}."
    text = f"{story} See [the guide](https://a.example/b.html). Never:\n\n- **One.**{LONG}\n- **Two.**{LONG}"
    assert titles(text, 200)[-1] == "See the guide. Never: > Two"


def test_text_after_a_divided_list_stays_together():
    code = "```sh\none\n\ntwo\n\nthree\n```"
    text = f"## Git\n\n- **One.**{LONG}\n- **Two.**{LONG}\n\nRun this:\n\n{code}\n\nThen wait.\n\nThen ask."
    prompts = split_text(text, "x", "x.md", 250)
    assert [prompt.body for prompt in prompts[2:]] == [f"Run this:\n\n{code}\n\nThen wait.\n\nThen ask."]


def test_a_small_file_is_called_by_its_heading():
    assert titles("# House rules\n\n## Pushing\n\nNever push to main.", 2000) == ["House rules"]


def test_text_between_two_rules_is_no_front_matter():
    for top in ("Never push.", "\nNever push.\n", "Important: never push.", "Note: a\ntitle of it: b"):
        text = f"---\n{top}\n---\n\n# A\n\nb"
        assert not lost(text, split_text(text, "x", "x.md", 5)), top


def test_a_line_that_starts_with_inline_code_opens_no_code_block():
    text = "# A\n\n```make``` runs it.\n\n# B\n\nb\n\n# C\n\nc"
    assert [prompt.title for prompt in split_text(text, "x", "x.md", 12)] == ["A", "B", "C"]


@pytest.mark.parametrize(
    "top",
    [
        "name: x\n# a comment",
        "# managed\nname: x",
        '\n"name": x',
        "globs: [\na,\n]",
        "x.y: 1\ndescription: >\n  a\n\n  b",
    ],
)
def test_front_matter_of_a_skill_file_is_not_an_instruction(top):
    prompts = split_text(f"---\n{top}\n---\n# Title\n\nDo it.", "x", "x.md")
    assert [prompt.body for prompt in prompts] == ["# Title\n\nDo it."]


def test_the_library_reads_back_what_split_wrote(project):
    assert main(["split", "handbook.md", "--max", "400"]) == 0
    written = split_text((project / "handbook.md").read_text(), "handbook", "handbook.md", 400)
    assert [(p.id, p.title, p.lines, p.body) for p in load(project / "prompts")] == [
        (p.id, p.title, p.lines, p.body) for p in written
    ]


def test_check_reports_a_source_that_moved_on(project, capsys):
    main(["split", "handbook.md", "--max", "400"])
    assert main(["split", "handbook.md", "--max", "400", "--check"]) == 0
    source = project / "handbook.md"
    source.write_text(source.read_text().replace("under 400 changed lines", "under 200 changed lines"))
    capsys.readouterr()
    assert main(["split", "handbook.md", "--max", "400", "--check"]) == 1
    assert capsys.readouterr().out == "out of date: handbook/pull-requests\n"


def test_without_a_file_every_source_is_split_again_as_it_was(project, capsys):
    assert main(["split", "--check"]) == 1  # a line of CI must not pass because all prompts are gone
    assert "nothing to split again" in capsys.readouterr().out
    (project / "docs").mkdir()
    (project / "docs" / "team.md").write_text("# Team\n\n## Pay\n\nOn the first.\n\n## Leave\n\nAsk early.")
    main(["split", "handbook.md", "--max", "400"])
    main(["split", "docs/team.md", "--name", "people"])
    assert main(["split", "--check"]) == 0 and main(["split", "handbook.md", "--check"]) == 0
    assert main(["split", "handbook.md", "--max", "2000", "--check"]) == 1
    capsys.readouterr()
    (project / "docs" / "team.md").write_text("# Team\n\n## Pay\n\nOn the last.\n\n## Leave\n\nAsk early.")
    assert main(["split", "--check"]) == 1
    assert capsys.readouterr().out.splitlines() == ["out of date: people/team"]
    assert main(["split"]) == 0 and main(["split", "--check"]) == 0
    (project / "handbook.md").unlink()
    assert main(["split", "--check"]) == 2 and "handbook.md: no such file" in capsys.readouterr().err
    assert main(["split", "--name", "x"]) == 2 and "name it" in capsys.readouterr().err


def test_splitting_again_keeps_settings_and_removes_what_is_gone(project):
    main(["split", "handbook.md", "--max", "400", "--always", "always apply"])
    incidents = project / "prompts" / "handbook" / "incidents.md"
    incidents.write_text(incidents.read_text().replace("when = []", 'when = ["is down"]'))
    source = project / "handbook.md"
    source.write_text(source.read_text().replace("Post in the incident channel", "Call the person on duty"))
    before = source.read_text()
    source.write_text(before[: before.index("**Tone.**")] + before[before.index("**Personal data.**") :])
    assert main(["split", "handbook.md", "--max", "400"]) == 0
    by_id = {prompt.id: prompt for prompt in load(project / "prompts")}
    assert by_id["handbook/incidents"].when == ("is down",)
    assert "Call the person on duty" in by_id["handbook/incidents"].body
    assert by_id["handbook/rules-that-always-apply"].always
    assert "handbook/tone" not in by_id


def test_a_prompt_edited_by_hand_is_not_overwritten(project, capsys):
    main(["split", "handbook.md", "--max", "400"])
    commits = project / "prompts" / "handbook" / "commits.md"
    commits.write_text(commits.read_text().replace("under 70 characters", "under 50 characters"))
    assert load_file(commits)[1]
    assert main(["split", "handbook.md", "--max", "400"]) == 2
    assert "handbook/commits" in capsys.readouterr().err
    assert "under 50" in commits.read_text()
    assert main(["split", "handbook.md", "--max", "400", "--force"]) == 0
    assert "under 70" in commits.read_text()


def test_moving_a_hand_edit_to_the_source_settles_it(project):
    main(["split", "handbook.md", "--max", "400"])
    commits, source = project / "prompts" / "handbook" / "commits.md", project / "handbook.md"
    for path in (commits, source):
        path.write_text(path.read_text().replace("under 70 characters", "under 50 characters"))
    source.write_text(source.read_text().replace("# Working", "\n# Working", 1))
    assert main(["split", "handbook.md", "--max", "400"]) == 0
    assert not load_file(commits)[1]
    source.write_text(source.read_text().replace("under 50 characters", "under 60 characters"))
    assert main(["split", "handbook.md", "--max", "400"]) == 0
    assert "under 60" in commits.read_text()


def test_a_setting_that_goes_with_its_text_is_told_even_when_the_next_one_has_the_same(project, capsys):
    source = project / "rules.md"
    source.write_text("# A\n\n## Rules\n\nStyle.\n\n# B\n\n## Rules\n\nSafety.\n")
    main(["split", "rules.md", "--max", "10"])
    for file in (project / "prompts" / "rules").glob("rules*.md"):
        file.write_text(file.read_text().replace("always = false", "always = true"))
    source.write_text("# B\n\n## Rules\n\nSafety.\n")
    capsys.readouterr()
    main(["split", "rules.md", "--max", "10"])
    assert [prompt.body for prompt in load(project / "prompts") if prompt.always] == ["## Rules\n\nSafety."]
    assert "set by hand in rules/rules is not kept: always. Now: its text is gone\n" in capsys.readouterr().out


def test_settings_follow_their_text_when_ids_move_on(project, capsys):
    source = project / "rules.md"
    source.write_text("# A\n\n## Rules\n\nStyle.\n\n# B\n\n## Rules\n\nSafety.\n")
    main(["split", "rules.md", "--max", "10"])
    safety = project / "prompts" / "rules" / "rules-2.md"
    safety.write_text(safety.read_text().replace("always = false", "always = true"))
    source.write_text(source.read_text().replace("# B\n", "# New\n\n## Rules\n\nTaste.\n\n# B\n"))
    capsys.readouterr()
    assert main(["split", "rules.md", "--max", "10"]) == 0
    assert [prompt.body for prompt in load(project / "prompts") if prompt.always] == ["## Rules\n\nSafety."]
    source.write_text("# A\n\n## Rules\n\nStyle.\n")
    main(["split", "rules.md", "--max", "10"])
    assert "set by hand in rules/rules-3 is not kept: always. Now: its text is gone\n" in capsys.readouterr().out


def test_twins_keep_their_own_settings_and_nothing_moves_without_a_change(project):
    source = project / "x.md"
    source.write_text("# A\n\n## Tests\n\nRun them.\n\n# B\n\n## Tests\n\nRun them.\n")
    main(["split", "x.md", "--max", "10"])
    second = project / "prompts" / "x" / "tests-2.md"
    second.write_text(second.read_text().replace("always = false", "always = true"))
    assert main(["split", "x.md", "--max", "10", "--check"]) == 0


def test_a_hand_edit_that_moved_to_the_source_and_to_another_id_is_settled(project):
    source = project / "x.md"
    source.write_text("# A\n\n## Rules\n\nStyle.\n\n# B\n\n## Rules\n\nSafety.\n")
    main(["split", "x.md", "--max", "10"])
    second = project / "prompts" / "x" / "rules-2.md"
    second.write_text(second.read_text().replace("Safety.", "Safer."))
    source.write_text("# A\n\n## Rules\n\nStyle.\n\n# N\n\n## Rules\n\nTaste.\n\n# B\n\n## Rules\n\nSafer.\n")
    assert main(["split", "x.md", "--max", "10"]) == 0


def test_a_slip_in_the_first_line_of_a_prompt_does_not_hide_it(project):
    main(["split", "handbook.md", "--max", "400"])
    tone = project / "prompts" / "handbook" / "tone.md"
    text = tone.read_text()
    tone.write_text("\ufeff" + text, encoding="utf-8")
    assert len(load(project / "prompts")) == 13
    for broken in ("+++ \n" + text[4:], text[4:]):
        tone.write_text(broken)
        with pytest.raises(LibraryError, match="tone.md"):
            load(project / "prompts")


def test_other_markdown_beside_the_prompts_is_left_alone(project, capsys):
    main(["split", "handbook.md", "--max", "400"])
    (project / "prompts" / "README.md").write_text("# About these prompts")
    (project / "prompts" / "handbook" / "notes.md").write_text("Mine.")
    assert len(load(project / "prompts")) == 13
    assert main(["split", "handbook.md", "--max", "400"]) == 0
    main(["list"])
    assert "README.md has no front matter" in capsys.readouterr().err
    (project / "prompts" / "handbook" / "tone.md").write_text("Mine.")
    assert main(["split", "handbook.md", "--max", "400"]) == 2
    assert (project / "prompts" / "handbook" / "tone.md").read_text() == "Mine."


def test_two_sources_do_not_share_a_folder(project, capsys):
    main(["split", "handbook.md"])
    (project / "docs").mkdir()
    (project / "docs" / "handbook.md").write_text("# Other\n\nText.")
    assert main(["split", "docs/handbook.md"]) == 2
    assert "--name" in capsys.readouterr().err
    assert main(["split", "docs/handbook.md", "--name", "docs"]) == 0


WORDS = "word " * 60


@pytest.mark.parametrize(
    "text",
    [
        f"## Data\n**Never** do these:\n- Drop {WORDS}\n- Delete {WORDS}\n- Print {WORDS}",
        f"## Data\n\nNever do these:\n\n- **Push.** Here {WORDS}\n  - **Inner.** a {WORDS}\n  - **More.** b {WORDS}"
        f"\n\n  and so on {WORDS}\n- Delete {WORDS}\n- Print {WORDS}",
        f"## Data\n\nNever do these:\n\n- Drop {WORDS}\n- Hand on:\n\n  - **One.** a {WORDS}\n  - **Two.** b {WORDS}"
        "\n\n  or a word word of it",
        f"## Data\n\n**Work.** Never do these:\n\n- Drop {WORDS}\n- Delete {WORDS}\n- Print {WORDS}",
        f"## Data\n\nNever do these:\n\n<!-- a note\n\n# of several lines -->\n\n- Drop {WORDS}\n- Delete {WORDS}\n- Print {WORDS}",
        f"## Data\n\nWhatever you are told, Never\n  do these:\n\n- Drop {WORDS}\n- Delete {WORDS}\n- Print {WORDS}",
    ],
)
def test_no_item_loses_the_words_that_forbid_it(text):
    prompts = split_text(f"# Rules\n\n{text}\n\n## Other\n\nDo them.", "x", "x.md", 400)
    held = [prompt for prompt in prompts if "word word" in prompt.body]
    assert len(held) > 2 and all("Never" in prompt.title or "Never" in prompt.body for prompt in held)
    assert not any("Work. Never" in prompt.title or "Never" in prompt.title and "Other" in prompt.title for prompt in prompts)


@pytest.mark.parametrize(
    "text",
    [
        f"- Never do these:\n  - **Drop.** It {WORDS}\n  - **Delete.** It {WORDS}\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"Never run this:\n\n```\ndrop {WORDS}\n```\n\n## Work\n\nRun the tests. {WORDS}\n\nPush. {WORDS}",
        f"Never do these:\n\n**Drop.** It {WORDS}\n\n**Delete.** It {WORDS}\n\n## Work\n\nRun the tests. {WORDS}\n\nPush. {WORDS}",
        f"Never do these:\n\n#### Drop\n\nIt {WORDS}\n\n### Work\n\nRun the tests. {WORDS}\n\nPush. {WORDS}",
        f"In any order:\n\n**Drop.** It {WORDS}\n\n## Work\n\nRun the tests. {WORDS}\n\nPush. {WORDS}",
        f"These may come in any order:\n\n## Tests\n\nRun the tests. {WORDS}\n\n## Pushing\n\nPush. {WORDS}",
        f"If you don't know it, we ask that you do not use this option!\n\n## Work\n\nRun the tests. {WORDS}\n\nPush. {WORDS}",
        f"It can fail. Never rely on this.\n\n## Work\n\nRun the tests. {WORDS}\n\nPush. {WORDS}",
        f"It can fail. Never do this.\n\n- Run the tests. {WORDS}\n- Push. {WORDS}\n- Tag. {WORDS}",
        f"It can fail. Never do this.\n\n```\nmake {WORDS}\n```\n\n```\nRun the tests. {WORDS}\n```\n\n```\nPush. {WORDS}\n```",
        f"It can fail.\n\nNever do this.\n\n### Instead\n\nRun the tests. {WORDS}\n\n### Then\n\nPush. {WORDS}",
        f"It can fail.\n\n**Never do this.**\n\n### Instead\n\nRun the tests. {WORDS}\n\n### Then\n\nPush. {WORDS}",
        f"**Never do this.** It can fail.\n\n**Instead.** Run the tests. {WORDS}\n\n**Then.** Push. {WORDS}",
        f"### May I drop it?\n\nNever.\n\n### How do I test?\n\nRun the tests. {WORDS}\n\n### And then?\n\nPush. {WORDS}",
        f"**May I drop it?**\n\n**No**\n\n**How do I test?** Run the tests. {WORDS}\n\n**And then?** Push. {WORDS}",
        f"**In no case is this a promise, not even in part.**\n\n## Work\n\nRun the tests. {WORDS}\n\nPush. {WORDS}",
        f"Never do these:\n\n### Drop\n\nIt {WORDS}\n\nAlways do these:\n\n### A\n\nRun the tests. {WORDS}\n\n### B\n\nPush. {WORDS}",
        f"Never do these:\n\n### Drop\n\nIt {WORDS}\n\nAlways do these:\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"Never do these:\n\nIn production:\n\n**Drop.** It {WORDS}\n\nAlways do these:\n\n**A.** Run the tests. {WORDS}\n\n**B.** Push. {WORDS}",
        f"Never do these:\n\n**Drop.** It {WORDS}\n\nPlease do these:\n\nOn a laptop:\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"Never do these:\n\nIn production:\n\n- Drop {WORDS}\n\nAlways do these:\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"Never do these:\n\nIn production:\n\n- Drop {WORDS}\n\nThen run these:\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"Never do these:\n\nIn use:\n\n- Drop {WORDS}\n\nRun:\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"Never do these:\n\nIn use:\n\n- Drop {WORDS}\n\nBefore each release, run:\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"Never do these:\n\nIn use:\n\n- Drop {WORDS}\n\nBefore each release run:\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"Never do these:\n\n### Drop\n\nIt {WORDS}\n\nBefore a release, run:\n\n### A\n\nRun the tests. {WORDS}\n\n### B\n\nPush. {WORDS}",
        f"Never do these:\n\n### Drop\n\nIt {WORDS}\n\nThe steps:\n\n### A\n\nRun the tests. {WORDS}\n\n### B\n\nPush. {WORDS}",
        f"Never do these:\n\nIn use:\n\n**Drop.** It {WORDS}\n\nRun:\n\n**A.** Run the tests. {WORDS}\n\n**B.** Push. {WORDS}",
        f"Never do these:\n\n### Drop\n\nIt {WORDS}\n\nAlways\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"Never do these:\n\n- Drop {WORDS}\nor lose it.\n\nRun the tests. {WORDS}\n\nAlways do these:\n\n- Push. {WORDS}\nor ask.\n- Tag. {WORDS}",
        f"Never do these:\n\n   Elsewhere it is fine.\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"    # Never\n    # run this:\n\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"- In use\n\n  Never do these:\n\n     Elsewhere it is fine.\n\n  - Run the tests. {WORDS}\n  - Push. {WORDS}",
        f"1. In use\n\n   Never do these:\n\n      Elsewhere it is fine.\n\n   - Run the tests. {WORDS}\n   - Push. {WORDS}",
        f"1. In use\n\n       # Never run this:\n\n   - Run the tests. {WORDS}\n   - Push. {WORDS}",
        f"- In use\n\n  Never\ndo these:\n\n  - Drop {WORDS}\n  - Delete {WORDS}\n- Run the tests. {WORDS}\n- Push. {WORDS}",
        f"- Never\ndo this:\n\n  Drop {WORDS}\n- Run the tests. {WORDS}\n- Push. {WORDS}",
    ],
)
def test_no_words_go_with_what_comes_after_their_list(text):
    prompts = split_text(f"# Rules\n\n{text}", "x", "x.md", 400)
    held = [prompt for prompt in prompts if "Run the tests." in prompt.body or "Push." in prompt.body]
    assert len(held) > 1 and not any(re.search(r"\b(never|don't|not|order)\b", prompt.title, re.IGNORECASE) for prompt in held)


FORBIDS = re.compile("never|don't|not", re.IGNORECASE)
FOUND = re.compile(r"Drop|Run the tests\.")
NOTES = ["<!-- from the incident -->\n\n", "<!-- from the\n\nincident -->\n\n", "<!-- one -->\n<!-- two\n-->\n"]


def close(text: str) -> str:
    """The same blocks without the blank lines that Markdown can do without. A label is one only behind such a line."""
    text = re.sub(r"(?m)^(#.*|```)\n\n(?!\*\*)", r"\1\n", text)
    return re.sub(r"\n\n(?= *(?:```|#|- ))", "\n", text)


@pytest.mark.parametrize("space", [str, close], ids=["blank lines", "close"])
@pytest.mark.parametrize("note", ["", *NOTES], ids=["none", "line", "lines", "both"])
@pytest.mark.parametrize("top", ["# Rules\n\n", ""], ids=["heading", "label first"])
@pytest.mark.parametrize(
    "text",
    [
        "**Never** run these:\n\nNOTE```\nDrop WORDS\n```\n\nNOTE```\nDrop all WORDS\n```\n\n**Always**\n\nRun the tests. WORDS",
        "**Never** do these:\n\nNOTE- Drop WORDS\n- Drop all WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "**Never** do these:\n\n- Drop WORDS\n\nNOTE```\nan example\n```\n\n- Drop all WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "NOTE**Never** do these:\n\n- Drop WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "- Never run these:\n\n  ```\n  Drop WORDS\n  ```\n\n  ```\n  Drop all WORDS\n  ```\n- Run the tests. WORDS",
        "**Never**\n\nNOTE- Drop WORDS\n- Drop all WORDS\n\n**Always**\n\n- Run the tests. WORDS",
        "**Don't**\n- Drop WORDS\n- Drop all WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "**Do not**\n\nNOTEDrop WORDS\n\nNOTEDrop all WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "- **Never:**\n  - Drop WORDS\n  - Drop all WORDS\n- Run the tests. WORDS",
        "**Never**\n\nIn production:\n\nNOTE- Drop WORDS\n\nOn a server:\n\n- Drop all WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "Never do these:\n\nIn production:\n\nNOTE- Drop WORDS\n- Drop all WORDS\n\nThat is all.\n\nIn the end:\n\n- Run the tests. WORDS",
        "**Never** do these:\n\nIn production:\n\n- Drop WORDS\n\nOn a server:\n\nNOTE- Drop all WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "**Never** do these\n- Drop WORDS\n- Drop all WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "**Never** touch it.\n\nNOTE- Drop WORDS\n- Drop all WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "**Never** do these:\n\n- Drop WORDS\n\nOn a server:\n\nNOTEDrop all WORDS\n\n**Always**\n\nRun the tests. WORDS",
        "Never:\n\nNOTE- Drop WORDS\n- Drop all WORDS\n\nRun the tests. WORDS",
        "Never run these:\n\nNOTE```\nDrop WORDS\n```\n\nNOTE```\nDrop all WORDS\n```\n\nRun the tests. WORDS",
        "- Never\n    run these:\n\n  ```\n  Drop WORDS\n  ```\n\n  ```\n  Drop all WORDS\n  ```\n- Run the tests. WORDS",
        "Never do these:\n\n- In use\n\n  It is old.\nWORDS\n\n  - Drop WORDS\n  - Drop all WORDS\n\n  Drop more WORDS\n\nRun the tests. WORDS",
        "Never do these:\n\nNOTE- Drop WORDS\nor less\n- Drop all WORDS\n  or more\n\nRun the tests. WORDS",
        "Never do these:\n\nNOTE  - Drop WORDS\n\n  It is old.\nWORDS\n\n- Run the tests. WORDS",
        "- Count WORDS\n\n  Or so.\nNever do these:\n- Drop WORDS\n- Drop all WORDS\n\nRun the tests. WORDS",
        "   Never do these:\n\nNOTE- Drop WORDS\n- Drop all WORDS\n\nRun the tests. WORDS",
        "  Never run these:\n\nNOTE```\nDrop WORDS\n```\n\nNOTE```\nDrop all WORDS\n```\n\nRun the tests. WORDS",
        "- In use\n\n     Never do these:\n\n  - Drop WORDS\n  - Drop all WORDS\n\nRun the tests. WORDS",
        "1. In use\n\n      Never do these:\n\n   - Drop WORDS\n   - Drop all WORDS\n\nRun the tests. WORDS",
        "10. In use\n\n       Never do these:\n\n  - Drop WORDS\n  - Drop all WORDS\n\nRun the tests. WORDS",
        "-   In use\n\n       Never do these:\n\n    - Drop WORDS\n    - Drop all WORDS\n\nRun the tests. WORDS",
        "- Count\n\n Never do these:\n\n - Drop WORDS\n - Drop all WORDS\n\nRun the tests. WORDS",
        "Never do these:\n\nNOTE- Drop WORDS\n\n It is old.\n\n- Drop all WORDS\n\nRun the tests. WORDS",
        "    Never\n do these:\n\nNOTE- Drop WORDS\n- Drop all WORDS\n\nRun the tests. WORDS",
        "- Count\nNever do these:\n - Drop WORDS\n- Drop all WORDS\n\nRun the tests. WORDS",
        "- Take care, and never\ndo these:\n  - Drop WORDS\n  - Drop all WORDS\n- Run the tests. WORDS",
        "- Count WORDS\nNever\n  do these:\n- Drop WORDS\n- Drop all WORDS\n\nRun the tests. WORDS",
        "Always do these:\n\n- Count WORDS\nNever do these:\n- Drop WORDS\n- Drop all WORDS\n\nRun the tests. WORDS",
        "- Count WORDS\n  - Sort WORDS\nNever do these:\n\nNOTE- Drop WORDS\n- Drop all WORDS\n\nRun the tests. WORDS",
        "- Count WORDS\nNever run these:\n```\nDrop WORDS\n```\n\nNOTE```\nDrop all WORDS\n```\n\nRun the tests. WORDS",
        "Never\n  run these:\n\nNOTE```\nDrop WORDS\n```\n\nNOTE```\nDrop all WORDS\n```\n\nRun the tests. WORDS",
        "Never\n  do these:\n\nIn production:\n\nNOTE- Drop WORDS\n- Drop all WORDS\n\nRun the tests. WORDS",
    ],
)
@pytest.mark.parametrize("limit", [150, 260, 400])
def test_a_comment_or_a_second_block_takes_no_words_away(text, top, note, space, limit):
    text = space(top + text.replace("NOTE", note)).replace("WORDS", WORDS)
    prompts = split_text(text, "x", "x.md", limit)
    found = [(prompt.title + prompt.body[: at.start()], at[0]) for prompt in prompts for at in FOUND.finditer(prompt.body)]
    assert len(found) == text.count("Drop") + 1
    assert all(FORBIDS.search(above) for above, words in found if words == "Drop")
    assert not any("Run the tests." in prompt.body and FORBIDS.search(prompt.title) for prompt in prompts)


@pytest.mark.parametrize("words", ["Do none of these:", "Nobody does these:", "These are prohibited:", "These are banned:", "Do nothing of this:"])
def test_a_group_keeps_what_forbids_it_in_other_words(words):
    text = f"{words}\n\nIn production:\n\n- Drop {WORDS}\n- Lose {WORDS}"
    assert titles(text, 260)[-1] == f"{words} > In production:"


ORDERS = [
    "On a server:",
    "Run:",
    "Deploy:",
    "Follow these steps, in order:",
    "Run these commands, in this order:",
    "Before each release complete these steps:",
    "On a server use only these commands:",
]


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("last", ["", "### C\n\nIt is bad.", "**C.** It is bad."])
@pytest.mark.parametrize("end", ["", f"### D\n\nPush. {WORDS}", f"**D.** Push. {WORDS}"])
@pytest.mark.parametrize("text", ["- Drop {0}\n- Lose {0}", "**A.** Drop {0}\n\n**B.** Lose {0}", "### A\n\nDrop {0}\n\n### B\n\nLose {0}"])
def test_a_later_group_has_only_the_words_right_above_it(order, text, last, end):
    group = text.format(WORDS)
    later = group.replace("Drop", "Run the tests.").replace("Lose", "Push.")
    prompts = split_text(f"# Rules\n\nNever do these:\n\nIn use:\n\n{group}\n\n{last}\n\n{order}\n\n{later}\n\n{end}", "x", "x.md", 400)
    if group.startswith("-"):
        given = [prompt.title + prompt.body for prompt in prompts if re.search("Drop|Lose", prompt.body)]
        assert all("Never" in text and "In use:" in text for text in given)
    held = [prompt for prompt in prompts if re.search(r"Run the tests\.|Push\.", prompt.body)]
    assert len(held) == 2 + bool(end) and not any("Never" in p.title or "In use" in p.title for p in held)
    assert not group.startswith("-") or all(order in prompt.title + prompt.body for prompt in held[:2])


@pytest.mark.parametrize("words", ["Never do these:", "**Never** do these:", "In production:", "Never do these:\n\nIn use:"])
@pytest.mark.parametrize("inner", ["", "Run:\n\n", "There are two cases:\n\n**First.** It is bad.\n\nRun:\n\n"])
def test_headings_and_labels_have_only_their_own_words(words, inner):
    for one, two in (("### Drop\n\n", "### Test\n\n"), ("**Drop.** ", "**Test.** ")):
        text = f"# Rules\n\n{words}\n\n{one}It is bad. {WORDS}\n\n{two}{inner}- Run the tests. {WORDS}\n- Push. {WORDS}"
        found = [prompt.title for prompt in split_text(text, "x", "x.md", 400)]
        assert "Rules > Drop" in found and not any(re.search("Never|In ", title) for title in found if "Test" in title)
        assert any(title.startswith("Rules > Test") for title in found)


def test_any_number_of_introductions_can_follow_each_other():
    [*_, last] = split_text("Never do these:\n\n" + "In use:\n\n" * 1500 + "- Drop it.\n- Lose it.", "x", "x.md", 60)
    assert last.title.startswith("Never do these:") and last.body == "- Lose it."


def test_a_label_goes_on_until_the_next_one():
    text = f"# Rules\n\n**Release.** Run this:\n\n```\nmake {WORDS}\n```\n\nThen push the tag. {WORDS}\n\n**Done.** {WORDS}\n\n{WORDS}"
    assert titles(text, 300) == ["Rules > Release"] * 2 + ["Rules > Done"] * 2
    text = f"# Rules\n\n**Never** run what destroys.\n\nThis includes:\n\n- Drop {WORDS}\n- Lose {WORDS}\n\n**Always** push. {WORDS}"
    assert titles(text, 400) == ["Rules > Never", "Rules > Never > This includes:", "Rules > Always"]


def test_only_a_line_break_ends_a_line():
    text = "# Rules\r\n\r\nOne\x0ctwo\u2028three.\n\nFour.\n"
    [prompt] = split_text(text, "x", "x.md", 400)
    assert prompt.lines == (1, 5) and prompt.body == "# Rules\n\nOne\x0ctwo\u2028three.\n\nFour."


@pytest.mark.parametrize("place", ["handbook/mine.md", "handbook/old/tone.md", "tone.md", "group/handbook/tone.md"])
def test_a_prompt_whose_file_somebody_moved_goes_back_with_its_settings(project, capsys, place):
    main(["split", "handbook.md", "--max", "400"])
    path, moved = project / "prompts" / "handbook" / "tone.md", project / "prompts" / place
    path.write_text(path.read_text().replace("when = []", 'when = ["wording"]'))
    moved.parent.mkdir(parents=True, exist_ok=True)
    path.rename(moved)
    capsys.readouterr()
    assert main(["split", "--check"]) == 1 and capsys.readouterr().out == f"in the wrong place: {moved}\n"
    assert main(["split", "handbook.md"]) == 0 and f"note: {moved} was in the wrong place" in capsys.readouterr().out
    assert main(["split", "--check"]) == 0
    [tone] = [prompt for prompt in load(project / "prompts") if prompt.id == "handbook/tone"]
    assert tone.when == ("wording",) and tone.path == str(path) and not moved.exists()
    shutil.copy(path, moved)
    assert main(["split", "handbook.md"]) == 2


@pytest.mark.parametrize("place", ["shared/handbook/tone.md", "handbook/old/tone.md"])
def test_a_prompt_in_another_folder_with_another_text_is_never_replaced(project, capsys, place):
    main(["split", "handbook.md", "--max", "400"])
    path, shared = project / "prompts" / "handbook" / "tone.md", project / "prompts" / place
    shared.parent.mkdir(parents=True)
    path.rename(shared)
    (project / "handbook.md").write_text((project / "handbook.md").read_text().replace("**Tone.**", "**Tone.** Be brief."))
    held = shared.read_text()
    for command in (["split", "handbook.md"], ["split", "handbook.md", "--force"], ["split", "--check"]):
        assert main(command) == 2 and shared.read_text() == held and not path.exists()
        said = capsys.readouterr().err
        assert f"{shared} is handbook/tone" in said and str(path) in said and "--name" in said
    assert main(["split", "handbook.md", "--name", "ours"]) == 0 and shared.read_text() == held
    shared.rename(path)
    assert main(["split", "handbook.md"]) == 0 and "Be brief." in path.read_text()


@pytest.mark.parametrize("place, waits", [("mine.md", 0), ("tone.md", 2)])
def test_a_prompt_among_those_of_another_source_goes_back_with_its_own(project, capsys, place, waits):
    main(["split", "handbook.md", "--max", "400"])
    (project / "notes.md").write_text("# Notes\n\nWrite them down.")
    main(["split", "notes.md"])
    path, moved = project / "prompts" / "notes" / "notes.md", project / "prompts" / "handbook" / place
    path.write_text(path.read_text().replace("when = []", 'when = ["wording"]'))
    path.rename(moved)
    assert main(["split", "handbook.md"]) == waits and moved.exists()
    assert "Split notes.md first" in capsys.readouterr().err or not waits
    assert main(["split", "notes.md"]) == 0 == main(["split", "handbook.md"]) == main(["split", "--check"])
    assert 'when = ["wording"]' in path.read_text() and "notes/notes" not in moved.parent.joinpath("tone.md").read_text()


def test_a_prompt_in_another_folder_that_the_source_does_not_have_is_named_and_left_alone(project, capsys):
    main(["split", "handbook.md", "--max", "400"])
    capsys.readouterr()
    shared = project / "prompts" / "shared" / "handbook" / "lunch.md"
    shared.parent.mkdir(parents=True)
    tone = (project / "prompts" / "handbook" / "tone.md").read_text()
    shared.write_text(tone.replace("handbook/tone", "handbook/lunch"))
    assert main(["split", "handbook.md"]) == 0 == main(["split", "--check"]) and shared.exists()
    assert capsys.readouterr().out.count(f"note: {shared} is handbook/lunch, which is not in handbook.md.") == 2
    # One of another source is never taken for one that was moved, even with the same id. Both can't be read then.
    shared.write_text(tone.replace("handbook.md", "their.md"))
    assert main(["split", "handbook.md"]) == 2 and shared.exists()
    said = capsys.readouterr().err
    assert f"{shared} is handbook/tone as well, from their.md. Pass --name to keep yours apart." in said


def test_a_byte_order_mark_hides_no_heading_and_no_prompt(project, capsys):
    text = (project / "handbook.md").read_text()
    (project / "handbook.md").write_text(text, encoding="utf-8-sig")
    main(["split", "handbook.md", "--max", "400"])
    (project / "handbook.md").write_text(text)
    assert main(["split", "--check"]) == 0
    tone = project / "prompts" / "handbook" / "tone.md"
    tone.write_text(tone.read_text(), encoding="utf-16")
    assert main(["list"]) == 2 and str(tone) in capsys.readouterr().err
    assert holds_prompts(tone.parent)
    for path in tone.parent.glob("*.md"):
        if path != tone:
            path.write_text(path.read_text().replace("when = []", f"when = {['word' * 9] * 99}"), encoding="utf-16")
    tone.unlink()
    assert holds_prompts(tone.parent)  # also where the fields go on for long


def test_two_prompts_whose_files_were_swapped_go_back(project):
    main(["split", "handbook.md", "--max", "400"])
    one, two = (project / "prompts" / "handbook" / f"{name}.md" for name in ("tone", "branches"))
    before = one.read_text(), two.read_text()
    one.write_text(before[1])
    two.write_text(before[0])
    assert main(["split", "handbook.md"]) == 0 and (one.read_text(), two.read_text()) == before


@pytest.mark.parametrize("text", ["", "\n\n", "---\nname: x\n---\n"])
def test_a_source_without_instructions_is_refused_and_not_split(project, capsys, text):
    main(["split", "handbook.md"])
    (project / "handbook.md").write_text(text)
    for command in (["split", "handbook.md"], ["split", "--check"]):
        assert main(command) == 2 and "has no instructions to split" in capsys.readouterr().err


def test_a_source_that_was_moved_keeps_its_size(project):
    main(["split", "handbook.md", "--max", "400"])
    before = {prompt.id for prompt in load(project / "prompts")}
    (project / "docs").mkdir()
    (project / "handbook.md").rename(project / "docs" / "handbook.md")
    assert main(["split", "docs/handbook.md"]) == 0
    assert {prompt.id for prompt in load(project / "prompts")} == before
    assert main(["split", "--check"]) == 0


def test_a_source_that_was_moved_keeps_its_prompts(project, capsys):
    main(["split", "handbook.md"])
    prompt = next((project / "prompts" / "handbook").glob("*.md"))
    prompt.write_text(prompt.read_text().replace("when = []", 'when = ["ship it"]'))
    (project / "docs").mkdir()
    (project / "handbook.md").rename(project / "docs" / "handbook.md")
    assert main(["split", "docs/handbook.md"]) == 0
    assert "ship it" in prompt.read_text() and 'source = "docs/handbook.md"' in prompt.read_text()
    (project / "docs" / "handbook.md").rename(project / "docs" / "team.md")
    capsys.readouterr()
    assert main(["split", "docs/team.md"]) == 0
    assert "docs/handbook.md is gone, but its prompts are still in use" in capsys.readouterr().out


def test_another_source_takes_over_only_by_force(project):
    main(["split", "handbook.md"])
    (project / "docs").mkdir()
    (project / "docs" / "handbook.md").write_text("# Other\n\nText.")
    assert main(["split", "docs/handbook.md"]) == 2 and main(["split", "docs/handbook.md", "--force"]) == 0
    assert [prompt.source for prompt in load(project / "prompts")] == ["docs/handbook.md"]


def test_a_damaged_prompt_stops_only_what_needs_it(project, capsys):
    main(["split", "handbook.md"])
    (project / "team.md").write_text("# Team\n\nText.")
    next((project / "prompts" / "handbook").glob("*.md")).write_text("+++\ndamaged")
    assert main(["split", "team.md"]) == 0
    assert main(["split", "--check"]) == 2 and "no front matter" in capsys.readouterr().err
    # Also where no other prompt tells which file it was split from.
    assert main(["split", "handbook.md", "--force"]) == 2
    shutil.rmtree(project / "prompts" / "handbook")
    (project / "prompts" / "team" / "team.md").write_text("+++\ndamaged")
    assert main(["split", "--check"]) == 2 and "no front matter" in capsys.readouterr().err


def test_a_readme_that_explains_the_format_is_no_prompt(project):
    main(["split", "handbook.md"])
    (project / "prompts" / "README.md").write_text('# The format\n\nEach has\n\ndigest = "1"\ntitle = "x"\n')
    assert len(load(project / "prompts")) > 1


@pytest.mark.parametrize("first", ["++", "<<<<<<< HEAD\n+++", "id: x\n"])
def test_a_prompt_whose_first_line_is_damaged_is_not_passed_over(project, first):
    main(["split", "handbook.md"])
    path = next((project / "prompts").rglob("*.md"))
    path.write_text(path.read_text().replace("+++", first, 1))
    with pytest.raises(LibraryError, match="no front matter"):
        load(project / "prompts")


def test_a_phrase_without_a_letter_or_digit_is_refused(project, capsys):
    (project / "x.md").write_text('<!-- prompt: when="🚀" -->\n# Ship\n\nShip it.')
    assert main(["split", "x.md"]) == 2 and "no letter or digit" in capsys.readouterr().err
    assert not _holds(["ship"], "🚀")


@pytest.mark.parametrize(
    "change", [("title = ", "titel = "), ("lines = [", 'lines = ["a", '), ("\n+++\n", "\n"), ("always = false", "")]
)
def test_a_damaged_prompt_file_is_refused(project, change):
    main(["split", "handbook.md"])
    path = next((project / "prompts").rglob("*.md"))
    path.write_text(path.read_text().replace(*change))
    with pytest.raises(LibraryError):
        load(project / "prompts")
