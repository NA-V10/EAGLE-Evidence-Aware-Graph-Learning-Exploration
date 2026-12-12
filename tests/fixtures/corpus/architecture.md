# Orion Architecture

Orion is a search platform built from three services.

## Components

The Ingest Service depends on the Message Queue.
The Query Engine uses the VectorStore class to find similar documents.

## Performance

The latency of Query Engine is 120 ms.

| Component | Language |
|-----------|----------|
| Query Engine | Python |
| Ingest Service | Go |
