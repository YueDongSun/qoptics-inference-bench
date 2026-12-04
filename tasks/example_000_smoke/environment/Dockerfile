FROM python:3.12.3-slim-bookworm

# Harbor agent image. Python 3.12 and uv match this repository.
# numpy and scipy are not installed: no spec section requires them.
# See docs/adr/0004-harbor-task-package.md.
COPY --from=ghcr.io/astral-sh/uv:0.9.7 /uv /usr/local/bin/uv

WORKDIR /app
