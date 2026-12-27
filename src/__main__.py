"""prompteng from a copy of this repository, with nothing installed: `python3 path/to/src list`.

The plugin starts it this way. Only this file has to run on an older Python.
"""

import json
import os
import sys

if sys.version_info >= (3, 11):
    from prompteng.cli import main

    raise SystemExit(main())

problem = "prompteng needs Python 3.11 or later, and python3 is {}.{}.".format(*sys.version_info)
if "hook" not in sys.argv:
    raise SystemExit(problem)
if json.load(sys.stdin).get("hook_event_name") == "SessionStart":
    problem += " No prompts are added, and nothing is verified."
    told = {"additionalContext": "Tell the person: " + problem}  # not every agent shows them what a hook says
    answer = {"systemMessage": problem, "hookSpecificOutput": {"hookEventName": "SessionStart", **told}}
    if "COPILOT_PLUGIN_ROOT" in os.environ:  # which looks for it elsewhere, and others refuse it there
        answer.update(told)
    print(json.dumps(answer))
