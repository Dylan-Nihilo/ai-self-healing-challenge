FROM python:3.11-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 workstation \
    && mkdir -p /data \
    && chown workstation:workstation /data /app

FROM base AS runtime
COPY --chown=workstation:workstation app ./app
COPY --chown=workstation:workstation seed ./seed
USER workstation
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS test
COPY requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY --chown=workstation:workstation app ./app
COPY --chown=workstation:workstation seed ./seed
COPY --chown=workstation:workstation tests ./tests
COPY --chown=workstation:workstation pyproject.toml ./
USER workstation
CMD ["python", "-m", "pytest"]
