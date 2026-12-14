# Gramps plugin registration: "pyscript" CLI tool that runs a Python file
# inside Gramps with the opened family tree bound to `db`.
register(
    TOOL,
    id="pyscript",
    name="Run Python Script",
    description="Runs the Python file named by GRAMPS_PYSCRIPT with the open tree as `db` (CLI only)",
    version="1.0.0",
    gramps_target_version="6.0",
    status=STABLE,
    fname="pyscript.py",
    authors=["Tamás Jablonkai"],
    authors_email=[""],
    category=TOOL_UTILS,
    toolclass="PyScript",
    optionclass="PyScriptOptions",
    tool_modes=[TOOL_MODE_CLI],
)
