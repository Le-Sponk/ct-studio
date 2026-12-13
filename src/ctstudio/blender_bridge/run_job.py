"""Entry script: ``blender -b <blend> --factory-startup --python-exit-code 113 --python
run_job.py -- <out>/job.json`` (as ``core/tools/blender.py`` starts it: 113 when this script
raises before ``main`` returns, e.g. an import error).

Puts CT Studio's source folder first on ``sys.path`` (Blender's Python has its own packages,
not CT Studio's) and runs the job; see docs/dev/BRIDGE.md.
"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # leave no __pycache__ in the add-on or CT Studio folders
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ctstudio.blender_bridge.blender_scene import BlenderScene
from ctstudio.blender_bridge.runner import main

sys.exit(main(sys.argv, BlenderScene()))
