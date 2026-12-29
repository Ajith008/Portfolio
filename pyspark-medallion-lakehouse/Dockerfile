FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
RUN useradd -m runner && chown -R runner /app
USER runner
ENTRYPOINT ["python", "-m", "medallion.pipeline"]
CMD ["--generate", "--input", "data/raw/events.jsonl", "--output", "data/lake"]
