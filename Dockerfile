FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml README.md config.yml ./
COPY src ./src
COPY data ./data
COPY reports ./reports
RUN mkdir -p assets docs
RUN pip install --no-cache-dir . && useradd --create-home app && chown -R app /app
USER app
CMD ["pack", "report"]
