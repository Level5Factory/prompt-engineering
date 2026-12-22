"""prompteng from a copy of this repository, with nothing installed: `python3 path/to/src list`.

The Claude Code plugin starts it this way. Only this file has to run on an older Python.
"""

import json
import sys

if sys.version_info >= (3, 11):
    from prompteng.cli import main

    raise SystemExit(main())

problem = "prompteng needs Python 3.11 or later, and python3 is {}.{}.".format(*sys.version_info)
if sys.argv[-1] != "hook":
    raise SystemExit(problem)
if json.load(sys.stdin).get("hook_event_name") == "SessionStart":
    print(json.dumps({"systemMessage": problem + " No prompts are added, and nothing is verified."}))
