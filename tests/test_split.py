import random

import pytest

from prompteng.cli import main
from prompteng.library import LibraryError, load, load_file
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


def test_front_matter_of_a_skill_file_is_not_an_instruction():
    prompts = split_text("---\nname: x\n# a comment\n---\n# Title\n\nDo it.", "x", "x.md")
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


def test_two_sources_do_not_share_a_folder(project, capsys):
    main(["split", "handbook.md"])
    (project / "docs").mkdir()
    (project / "docs" / "handbook.md").write_text("# Other\n\nText.")
    assert main(["split", "docs/handbook.md"]) == 2
    assert "--name" in capsys.readouterr().err
    assert main(["split", "docs/handbook.md", "--name", "docs"]) == 0


@pytest.mark.parametrize(
    "change", [("title = ", "titel = "), ("lines = [", 'lines = ["a", '), ("+++\n", "", 1), ("always = false", "")]
)
def test_a_damaged_prompt_file_is_refused(project, change):
    main(["split", "handbook.md"])
    path = next((project / "prompts").rglob("*.md"))
    path.write_text(path.read_text().replace(*change))
    with pytest.raises(LibraryError):
        load(project / "prompts")
