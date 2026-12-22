"""The official client against `python -m prompteng mcp`, over standard input and output."""

import json
import os
import re
import sys

import pytest
from conftest import sent

from prompteng.cli import main


def ids(answer):
    return re.findall(r'<prompt id="([^"]+)"', answer["text"])


def test_an_agent_can_list_prepend_and_verify(project):
    pytest.importorskip("mcp")
    import anyio
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    (project / "handbook.md").open("a").write(
        "\n<!-- prompt: role=night-shift -->\n## At night\n\nWake nobody.\n\n## List\n"
    )
    long = "\n<!-- prompt: role=night-shift -->\n### Rooms\n\n" + "word " * 2000
    (project / "handbook.md").open("a").write(long)
    with (project / "prompteng.toml").open("a") as file:
        file.write('[context]\nrole = "ROLE"\n')
    main(["split", "handbook.md", "--max", "400"])

    async def talk():
        server = StdioServerParameters(
            command=sys.executable, args=["-m", "prompteng", "mcp"], cwd=project, env=dict(os.environ)
        )
        async with stdio_client(server) as streams, ClientSession(*streams) as client:
            await client.initialize()

            async def call(name, /, **arguments):
                result = await client.call_tool(name, arguments)
                return json.loads(result.content[0].text)

            names = [tool.name for tool in (await client.list_tools()).tools]
            found = await call("prepend_prompts", message="push this fix to main")
            named = await call("prepend_prompts", message="The site is down!", ids=["handbook/incidents"])
            await client.call_tool("prepend_prompts", {"message": "x", "start": True, "context": {"rol": "slip"}})
            for wrong, says in (({"context": {"rol": "slip"}}, "names role"), ({"ids": ["x/y"]}, "no prompt named x/y")):
                refused = await client.call_tool("prepend_prompts", {"message": "x", **wrong})
                assert says in refused.content[0].text
            held = await call("verify", event="before-action", tool="Bash", input={"command": "rm -rf /"})
            assert "handbook/incidents" in [prompt["id"] for prompt in sent(project)["prompts"]]  # nothing is forgotten
            failed = await call("verify", event="before-action", tool="Bash", input={"command": "crash"})
            assert failed["verified"] is False and "planted crash" in failed["note"]  # short, and never silent
            again = [
                await call("prepend_prompts", message="push this fix to main", kept=kept) for kept in (False, True)
            ]
            assert [bool(ids(each)) for each in again] == [True, False]  # the first as in a second conversation
            night = await call("prepend_prompts", message="hello", context={"role": "night-shift"})
            other = await call("prepend_prompts", message="hello", context={"role": "night-shift"}, agent="helper")
            # What did not fit is longer than the budget, and comes when the agent does as it is told.
            rooms = await call("prepend_prompts", message="hello", ids=["handbook/rooms"], agent="helper", kept=True)
            assert "word " * 1999 in rooms["text"] and "did not fit" not in rooms["text"]
            assert ids(rooms) == ["handbook/rooms"]
            await call("verify", event="before-action", tool="Bash", input={"command": "ls"}, agent="helper")
            heard = [prompt["id"] for prompt in sent(project)["prompts"]]
            assert sent(project)["session"] == "helper"
            await call("prepend_prompts", message="hello", start=True)
            await call("verify", event="after-response", text="Hello.")
            damaged = next((project / "prompts").rglob("*.md"))
            damaged.write_bytes(b"+++\nid = '\xff'\n")
            assert f"{damaged}: 'utf-8'" in (await client.call_tool("list_prompts", {})).content[0].text
            return names, found, named, held, night, other, heard

    names, found, named, held, night, other, heard = anyio.run(talk)
    assert names == ["list_prompts", "prepend_prompts", "verify"]
    assert ids(found)[0] == "handbook/branches"
    # The agent has the message already, so it does not pay for it again, nor for what is empty.
    assert found["text"].endswith("</prompts>") and found.keys() == {"text", "decision", "verified"}
    assert ids(named) == ["handbook/incidents"]
    assert ids(night) == ids(other) == ["handbook/at-night"]
    assert heard == ["handbook/at-night", "handbook/rooms"]
    asked = "did not fit: handbook/rooms. Before you go on, call prepend_prompts again with its id in ids"
    assert f"{asked} and kept=true." in night["text"]
    assert f"{asked}, agent='helper' and kept=true." in other["text"]
    assert (held["decision"], held["verified"]) == ("deny", True)
    assert sent(project)["prompts"] == []
    assert not (project.parent / "state").exists()  # what one process knows of its agents ends with it
