FROM python:3.12.3-slim-bookworm

# Harbor verifier image. Packages are installed at build time so
# tests/test.sh does not use the network.
# numpy and scipy are not installed: no spec section requires them.
# See docs/adr/0004-harbor-task-package.md.
COPY --from=ghcr.io/astral-sh/uv:0.9.7 /uv /usr/local/bin/uv

RUN uv pip install --system pytest==9.2.0

WORKDIR /app

COPY . /tests/
