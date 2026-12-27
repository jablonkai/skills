# Python

`uv.lock` uv, `poetry.lock` Poetry, `pdm.lock` PDM, `requirements.in` with a compiled
`requirements.txt` pip-tools or `uv pip compile`. The header of a compiled file has the exact
command that made it; rerun that with `--upgrade` instead of editing the output.

| | uv | Poetry |
|---|---|---|
| Outdated | `uv tree --outdated --depth 1` | `poetry show --outdated --top-level` |
| Within ranges | `uv lock --upgrade` | `poetry update` |
| Raise one | `uv add 'pkg>=X'` (`--dev`, `--group g`) | `poetry add 'pkg@^X'` (`--group g`) |
| Clean install | `uv sync --locked` | `poetry install` after `poetry check --lock` |

- `uv lock --upgrade` leaves the bounds in `pyproject.toml` alone: raise lower bounds with
  `uv add`, and lift upper caps (`<2`) that stop an intended major. `uv add` may reformat the
  list it touches; restore the original layout.
- Plain `requirements.txt`: install into a fresh virtual environment, never the system one.

## Traps

- **`requires-python` decides what resolves.** uv solves for the whole declared range and may
  lock several versions of one package behind markers. Don't raise it to get a newer release.
  Declare a lower bound that is available on the oldest supported Python.
- Run the tests on the oldest supported Python as well:
  `uv run --isolated --python 3.11 pytest`.
- **pydantic 1 → 2**: `Optional[X]` without a default becomes *required*; numbers are no
  longer coerced to `str` (`coerce_numbers_to_str=True` restores it). `.dict()`, `.json()`,
  `parse_obj`, `@validator`, `class Config` and `orm_mode` became `model_dump()`,
  `model_dump_json()`, `model_validate`, `@field_validator`, `model_config = ConfigDict(...)`
  and `from_attributes`. `bump-pydantic` handles the renames, not the behaviour.
- **pandas 2 → 3**: copy-on-write makes chained assignment (`df[a][mask] = x`) a silent
  no-op, and strings get the `str` dtype instead of `object`.
- **numpy 1 → 2**: compiled packages must be built for numpy 2, so update them together.
- **SQLAlchemy 1.4 → 2**: run the tests on 1.4 with `SQLALCHEMY_WARN_20=1` first.
- Show deprecations with `python -W default -m pytest`; `filterwarnings` in the config may
  hide them.
