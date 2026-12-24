# Owedback in a container. The database, the files and the secret key live in /data.
FROM python:3.14-slim AS build
RUN pip install --no-cache-dir --disable-pip-version-check uv==0.11.32
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --extra scans --extra ai --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --extra scans --extra ai --no-editable

FROM python:3.14-slim
RUN useradd --system --uid 10001 --home-dir /data owedback && install -d -o owedback -m 700 /data
COPY --from=build /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH OWEDBACK_DATA=/data PYTHONUNBUFFERED=1
USER owedback
WORKDIR /data
VOLUME /data
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=4)"]
CMD ["owedback", "serve", "--host", "0.0.0.0", "--port", "8080"]
