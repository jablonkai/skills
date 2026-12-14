"""Run a Python file inside Gramps with the open family tree as `db`.

Driven by environment variables set by run_script.sh:
  GRAMPS_PYSCRIPT         absolute path of the script to execute
  GRAMPS_PYSCRIPT_ARGV    JSON list passed to the script as sys.argv[1:]
  GRAMPS_PYSCRIPT_STATUS  file that receives "ok" or the traceback, because
                          Gramps swallows tool exceptions and always exits 0

The script's globals: db (the open tree), dbstate, user (a quiet CLI User for
APIs that want one).
"""

import json
import os
import runpy
import sys
import traceback

from gramps.cli.user import User
from gramps.gui.plug import tool


class PyScript(tool.Tool):
    def __init__(self, dbstate, user, options_class, name, callback=None):
        tool.Tool.__init__(self, dbstate, options_class, name)
        status_file = os.environ.get("GRAMPS_PYSCRIPT_STATUS")
        script = os.environ.get("GRAMPS_PYSCRIPT")
        status = "ok"
        # A quiet CLI user keeps progress bars out of the script's stdout.
        quiet_user = User(quiet=True, auto_accept=True)
        try:
            if not script:
                raise RuntimeError("GRAMPS_PYSCRIPT is not set")
            argv = json.loads(os.environ.get("GRAMPS_PYSCRIPT_ARGV", "[]"))
            old_argv = sys.argv
            sys.argv = [script] + argv
            try:
                runpy.run_path(
                    script,
                    init_globals={"db": self.db, "dbstate": dbstate, "user": quiet_user},
                    run_name="__main__",
                )
            finally:
                sys.argv = old_argv
        except SystemExit as exc:
            if exc.code not in (None, 0):
                status = f"exit {exc.code}"
        except BaseException as exc:
            # Drop this plugin's and runpy's frames: start at the script itself.
            tbe = traceback.TracebackException.from_exception(exc)
            frames = [f for f in tbe.stack if f.filename != __file__ and "<frozen" not in f.filename]
            tbe.stack = traceback.StackSummary.from_list(frames)
            status = "".join(tbe.format())
        if status != "ok":
            sys.stderr.write(status + "\n")
        if status_file:
            with open(status_file, "w", encoding="utf-8") as fh:
                fh.write(status)


class PyScriptOptions(tool.ToolOptions):
    def __init__(self, name, person_id=None):
        tool.ToolOptions.__init__(self, name, person_id)
        self.options_dict = {}
        self.options_help = {}
