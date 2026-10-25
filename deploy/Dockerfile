# syntax=docker/dockerfile:1

# The hosted demo (ARCHITECTURE.md section 11): one container serves the API and the built
# dashboard on port 7860. The story is seeded during the build, so the container starts in
# seconds and opens the story at its landing day.
#
#   docker build -f deploy/Dockerfile -t urjanetra .
#   docker run -p 7860:7860 urjanetra

FROM node:24.12.0-trixie-slim AS dashboard
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.13.0-python3.12-trixie-slim

# A non-root user with uid 1000, which Hugging Face Spaces also requires.
RUN useradd --create-home --uid 1000 demo

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    URJANETRA_DATA_DIR=/app/data \
    URJANETRA_FRONTEND_DIST=/app/frontend/dist

WORKDIR /app/backend
# The dependencies first, so a change to the code does not install them again.
COPY backend/pyproject.toml backend/uv.lock backend/README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
RUN uv sync --frozen --no-dev --no-editable

COPY --from=dashboard /build/frontend/dist /app/frontend/dist

RUN mkdir /app/data && chown demo /app/data
USER demo
RUN /opt/venv/bin/urjanetra seed --out /app/data

EXPOSE 7860
# Hosts such as Render name the port in PORT; without it the demo listens on 7860.
CMD ["sh", "-c", "exec /opt/venv/bin/urjanetra serve --host 0.0.0.0 --port \"${PORT:-7860}\""]
