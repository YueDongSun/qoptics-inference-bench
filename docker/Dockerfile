FROM python:3.12.3-slim-bookworm

# Repository baseline image. Python 3.12, uv, and the locked dependency
# groups match pyproject.toml and `make setup`. Harbor task images repeat
# the Python and uv pins inside each task directory, because Harbor builds
# that directory alone. numpy and scipy are not installed: no spec section
# requires them. See docs/adr/0004-harbor-task-package.md.
COPY --from=ghcr.io/astral-sh/uv:0.9.7 /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock README.md /opt/qoinfer/
COPY src /opt/qoinfer/src
RUN uv sync --frozen --all-groups --no-editable --directory /opt/qoinfer

ENV PATH="/opt/qoinfer/.venv/bin:${PATH}"
