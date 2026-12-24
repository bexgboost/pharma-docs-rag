FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 PATH=/app/.venv/bin:$PATH PORT=8080
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
COPY . .
# Streamlit serves static/ as files; only PDFs go there, because it serves any file
RUN mkdir -p static && cp -r data/vidore_pharma/pdfs static/pdfs
# No file watcher: it can show visitors a "File change" notice, and no code changes on the server
CMD streamlit run app.py --server.port=$PORT --server.address=0.0.0.0 --server.fileWatcherType=none
