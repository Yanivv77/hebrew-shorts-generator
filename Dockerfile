# Stage 1: build React
FROM node:26-slim AS frontend-builder
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

# Stage 2: Python runtime
FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv
WORKDIR /app
# culmus provides "David CLM", the Hebrew subtitle font
RUN --mount=type=cache,target=/var/lib/apt/lists --mount=type=cache,target=/var/cache/apt \
    apt-get update && apt-get install -y --no-install-recommends ffmpeg curl culmus
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --frozen --no-dev --no-cache --compile-bytecode
COPY backend/ .
COPY --from=frontend-builder /frontend/dist /app/static
RUN mkdir -p /app/uploads /app/output /app/fonts && \
    curl -fL "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSansHebrew/NotoSansHebrew-Bold.ttf" \
        -o /app/fonts/NotoSansHebrew-Bold.ttf || echo "⚠️  Hebrew font download failed"
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD curl -fsS http://localhost:8000/health || exit 1
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
