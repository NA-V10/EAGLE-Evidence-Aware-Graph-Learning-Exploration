FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home eagle
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[parsers,api,neo4j,qdrant]"
USER eagle
EXPOSE 8000
CMD ["uvicorn", "eagle.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
