# Contributing to Flowify

Thanks for helping. Issues, bug reports with a repo that reproduces them, and pull requests are all welcome.

## Set up

You need Python 3.11+, Node 20+ and git.

```bash
git clone https://github.com/mimo1999/Flowify_toolkit && cd Flowify_toolkit
bash run.sh                # creates the venv and node_modules, starts both servers
```

Or by hand:

```bash
cd backend && python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000 --reload --reload-dir app

cd frontend && npm install && npm run dev                  # http://localhost:5173
```

Set `LLM_PROVIDER=heuristic` for fast, offline ingests while you work.

## Test

Run from the repository root, not from `tests/`:

```bash
pytest tests/ --ignore=tests/test_integration.py   # no server needed
cd frontend && npm run build                       # the UI must build
```

Unset `ANTHROPIC_API_KEY` first: the Claude review tests use a fake client. `tests/test_integration.py` needs a backend running on `:8000`.

## Before you open a pull request

- One change per pull request, with a test that fails without it.
- Keep it small. Flowify itself will tell you if it could be split (*could be split* in the review screen).
- Run Flowify on your own branch: **Local changes** shows what your edit can break and what needs a human.
- Rules that are easy to miss:
  - In every backend file, `from .models import` comes before other app imports.
  - Call edges are resolved in tiers and an ambiguous call is dropped, never fanned out to every function with that name (`tests/test_self_graph.py::test_no_same_name_call_fanout`).
  - The hosted tier has 512 MB: never load a graph twice (`tests/test_ingest_scaling.py`).
  - Anything that runs git must validate refs against `_GIT_REF` and stay local-mode only.

[AGENTS.md](AGENTS.md) and [docs/architecture.md](docs/architecture.md) describe the architecture in more depth. [docs/change-risk.md](docs/change-risk.md) explains how changes are scored.

## Good first issues

Issues labelled [`good first issue`](https://github.com/mimo1999/Flowify_toolkit/labels/good%20first%20issue) are scoped to one file and have the expected behaviour written down.
