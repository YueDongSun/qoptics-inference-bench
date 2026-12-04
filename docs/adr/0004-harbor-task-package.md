# 4. Harbor task package

Date: 2026-12-04

Status: accepted

## Context

Tasks are execution-graded and Terminal-Bench shaped. ADR 0002 fixed the
directory roles and the local vacuity check. It did not make a task directory
a package the Harbor runner accepts.

The live Harbor task format (schema 1.4, documented at
`https://docs.harborframework.com/tasks/configuration` and
`https://docs.harborframework.com/tasks/verifier`, and in the
`harbor task init` templates under `src/harbor/cli/template-task/`) is:

- `instruction.md`
- `task.toml` with `schema_version = "1.4"`, `[task]`, `[metadata]`,
  `[verifier]`, `[agent]`, and `[environment]`
- `environment/Dockerfile` (agent image; build context is `environment/`)
- `solution/solve.sh`
- `tests/test.sh`, which writes `/logs/verifier/reward.txt`
- `tests/test_outputs.py` when the verifier uses pytest
- `tests/Dockerfile` when verification runs in a separate image

`harbor task init` defaults to a separate verifier. That image must contain
`/tests/test.sh`; Harbor does not upload tests into it. Agent outputs reach
it only through the top-level `artifacts` list. The shared-verifier template
installs uv with `curl` at trial time. This repository's earlier decision is
that a task run uses the network disabled, and Harbor's default lint flags
runtime installs in a separate verifier.

`make validate` still does not build images.

## Decision

Each `tasks/<task_id>/` is a single-step Harbor schema 1.4 package.

`task.toml` keeps the engineering fields from ADR 0002 under `[metadata]`:
`id`, `family`, `difficulty`, `spec_ref`, `timeout_sec` (whole seconds),
`author`, `status` (`draft` or `ready`), and `format_demo`. `[task].name` is
`qoinfer/<task_id>`. `[agent].timeout_sec` and `[verifier].timeout_sec` equal
`metadata.timeout_sec`. `[environment].build_timeout_sec` is 600.
`[environment].workdir` and `[verifier.environment].workdir` are `/app`.
Network mode for the agent and the verifier is `no-network`.
`environment_mode` is `separate`. Prebuilt `docker_image` values are rejected
so the Dockerfiles in the task are the images Harbor builds. Multi-step
tasks are outside this foundation.

`environment/Dockerfile` uses `python:3.12.3-slim-bookworm` and
`ghcr.io/astral-sh/uv:0.9.7`. It does not install pytest and does not copy
tests or the solution. `tests/Dockerfile` uses the same base and uv pins,
installs `pytest==9.2.0` (the pin in `pyproject.toml`), and copies the tests
to `/tests`. numpy and scipy are not installed.

`tests/test.sh` runs pytest and writes `1` or `0` to
`/logs/verifier/reward.txt`. It does not install packages. The local harness
may set `QOINFER_VERIFIER_LOG_DIR` and `QOINFER_TESTS_DIR`; a Harbor trial
leaves them unset. `make validate` runs that script after the direct pytest
check: the solution must score `1`, and a do-nothing run must fail a
collected test and score `0`.

`docker/Dockerfile` is the repository image. Its build context is the
repository root. It installs the locked dependency groups with
`uv sync --frozen --all-groups --no-editable`, including this package.
Harbor does not build that file. Task images repeat the Python and uv pins
because each task build context is only its own directory.

`example_000_smoke` stays a format demo. The instruction assigns the integer
1 in `artifacts/result.json`. The separate verifier receives that file as
`/app/artifacts/result.json`. It is not a scientific task.

`tools/new_task.py` writes this package for a new id. The solution and
`tests/test_outputs.py` it writes are placeholders.

## Consequences

A directory that passes `make validate` has the Harbor file contract and a
non-vacuous reward script. It has not been executed by `harbor run` unless
that command's output is in the pull request. Image build is still outside
`make validate`. Scientific pass criteria still wait on the owner.

Default `harbor lint` is the static check for this package. The optional
rules `unpinned-image` and `root-agent` are not selected. Image references
stay tags, as in ADR 0002; this repository does not pin images by sha256
digest. The agent user is unset, as in the Harbor task template.
