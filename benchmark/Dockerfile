FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates git \
    && rm -rf /var/lib/apt/lists/* \
    && curl -LsSf https://astral.sh/uv/install.sh | sh

ENV PATH="/root/.local/bin:${PATH}"
WORKDIR /workspace/prefect

# Build with the repository checkout as context. The image supplies a
# repeatable Python/uv environment; evaluation still runs against this checkout.
COPY . .
RUN uv sync --frozen

CMD ["uv", "run", "pytest", "tests/server/orchestration/test_validate_deployment_concurrency_at_running.py"]
