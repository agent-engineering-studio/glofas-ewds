# glofas-ewds with every extra: the library, the command line, the MCP server,
# the API the demo asks (demo/api.py) and Jupyter for the notebooks. The page
# of the demo is another image, built from demo/web.
#
#   docker compose up            the demo, on http://localhost:3008
#   docker build -t glofas-ewds:local .
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    DATA_ROOT=/data \
    GLOFAS_EWDS_RUN=

WORKDIR /app

# The dependencies first: this layer is rebuilt only when they change.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --all-extras --group demo --group examples --no-install-project

COPY README.md LICENSE ./
COPY src src
RUN uv sync --locked --no-dev --all-extras --group demo --group examples --no-editable

# Fail the build, not the first run, if a system library is missing.
RUN python -c "import netCDF4, cdsapi, mcp, starlette, uvicorn, glofas_ewds"

COPY demo/api.py demo/api.py
COPY demo/places demo/places
COPY scripts scripts
COPY notebooks notebooks

RUN useradd --create-home glofas && mkdir -p /data/glofas-ewds && chown -R glofas /data /app/notebooks
USER glofas
VOLUME /data

EXPOSE 8008
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8008/api/health', timeout=4)"]

CMD ["uvicorn", "--app-dir", "demo", "api:app", "--host", "0.0.0.0", "--port", "8008"]
