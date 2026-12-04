# qoptics-inference-bench

Execution-graded agent benchmark: inferring quantum-optics experiment
parameters from synthetic count data. Package name: `qoinfer`.

Scientific definitions are not written yet. `spec/` is headings and
`TODO(owner)` markers. `example_000_smoke` is a format demo, not a physics
task.

## Status

| Piece | State |
| --- | --- |
| M0 scaffold | merged |
| Harbor task package | schema 1.4 layout, reward entrypoint, harness smoke |
| `spec/` | headings only |
| Tasks | `example_000_smoke` format demo |

## Quickstart

```sh
make setup && make check
```

`make check` formats, lints, typechecks `src/`, runs pytest, and validates
every task. It does not build images and it does not run the Harbor CLI.

## Terminal-Bench (Harbor)

`tasks/<task_id>/` is a Harbor schema 1.4 package. The agent image is
`environment/Dockerfile`. The verifier image is `tests/Dockerfile`. Both
Dockerfiles use Python 3.12.3 and uv. The verifier Dockerfile installs
pytest 9.2.0.
numpy and scipy are not installed. `tests/test.sh` runs the hidden pytest
module and writes `/logs/verifier/reward.txt` (`1` or `0`).

`example_000_smoke` checks that path. It asks for `artifacts/result.json`.
It is not a scientific task.

`docker/Dockerfile` is the repository image: the locked Python environment
and this package. Harbor does not build it. Task images repeat the Python
and uv pins because Harbor's build context is the task directory.

Harbor's documented oracle command, which needs Docker, is:

```sh
uv tool install harbor
harbor run -p tasks/example_000_smoke -a oracle
```

The local gate remains `make check`.

## Add a task

```sh
uv run python tools/new_task.py <family>_<nnn>_<slug>
```

Then replace the draft instruction, `solution/solve.sh`, and
`tests/test_outputs.py`. Keep `tests/test.sh` as the reward entrypoint.
Name output paths in the instruction. Do not describe hidden tests.
Read tolerances from [`spec/TOLERANCES.md`](spec/TOLERANCES.md) by name. Do not
edit `spec/`. If a value is missing, open a `needs-science-decision` issue.
Do not invent a model, a dataset, or a tolerance.

The package contract is [docs/adr/0004-harbor-task-package.md](docs/adr/0004-harbor-task-package.md).

## Contract

- Agent rules: [AGENTS.md](AGENTS.md)
- Science (owner-only): [spec/](spec/)
- Task format: [docs/adr/0004-harbor-task-package.md](docs/adr/0004-harbor-task-package.md)
- Milestone table: [PROGRESS.md](PROGRESS.md)
