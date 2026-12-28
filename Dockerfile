# Build stage: Astral's uv image installs the locked packages. uv isn't in the final image.
# Source: https://docs.docker.com/build/building/best-practices/#use-multi-stage-builds
# Source: https://docs.docker.com/build/building/best-practices/#pin-base-image-versions
FROM ghcr.io/astral-sh/uv:0.14.0-python3.13-trixie-slim@sha256:c6596cb2d83b5631eadfed47fc0e764ff04410627982464a773739d93a8a23a6 AS build
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# The Docker Official Image for Python
FROM python:3.13-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /app
COPY --from=build /app/.venv .venv
COPY alembic.ini ./
COPY migrations migrations
COPY cclog cclog
ENV PATH="/app/.venv/bin:$PATH"
# Source: https://docs.docker.com/build/building/best-practices/#user
USER nobody
# Applies the migrations, then starts the collector.
# Source: https://docs.docker.com/reference/dockerfile/#exec-form-entrypoint-example
CMD ["sh", "-c", "python -m alembic upgrade head && exec uvicorn cclog.collector:app --host=0.0.0.0 --port=14318 --no-access-log"]
