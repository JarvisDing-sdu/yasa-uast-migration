"""Four extra build targets frozen after the question bank. The default command
builds and exports. Use --api or --clients before all other options to check
links or inspect client UASTs using the same exports.
"""

import json
import sys
import projects
from family import ROOT

PLAN = ROOT / "real/heldout.json"
API = ROOT / "real/heldout-expected.json"
ANCHORS = ROOT / "real/heldout-anchors.json"


if __name__ == "__main__":
    # Isolate this plan from the development set, including in imported commands.
    projects.PLAN = PLAN
    projects.PROJECTS = json.loads(PLAN.read_bytes())
    command = sys.argv[1:2]
    if command in (["--api"], ["--clients"]):
        del sys.argv[1]
        import api_checks

        api_checks.API = API
        if command == ["--api"]:
            api_checks.main()
        else:
            import client_trees

            client_trees.ANCHORS = ANCHORS
            client_trees.main()
    else:
        projects.main()
