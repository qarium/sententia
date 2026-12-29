# Sententia

FastAPI-based search and RAG engine for local Markdown files.

Sententia indexes Markdown files using FAISS + Sentence-Transformers and provides two access modes:

- **REST API** — HTTP endpoints for search, Q&A (RAG), and file reading
- **MCP Server** — tools for integration with MCP clients

## Features

- Semantic search over indexed documents
- RAG pipeline — answer generation based on relevant chunks
- OpenAI, Ollama, and Anthropic as LLM providers
- Persistent and in-memory indexing modes
- File content reading by path

## Quick Start

The project needs Python 3.11 or newer.

Put the settings into a `.env` file in the working directory:

```bash
# .env
SENTENTIA_DATA_DIR=/path/to/markdown/docs
SENTENTIA_LLM_PROTOCOL=openai
SENTENTIA_LLM_URL=https://api.openai.com
SENTENTIA_LLM_MODEL=gpt-4
SENTENTIA_LLM_TOKEN=sk-...
```

Run without arguments — every setting comes from the env file:

```bash
python -m sententia
```

A value given on the command line overrides the env file.

??? note "Local run with Ollama (no token required)"
    ```bash
    # .env
    SENTENTIA_DATA_DIR=/path/to/markdown/docs
    SENTENTIA_LLM_PROTOCOL=ollama
    SENTENTIA_LLM_URL=http://localhost:11434
    SENTENTIA_LLM_MODEL=llama3
    ```

Once started, the API is available at `http://localhost:8000`.

When the start fails, the operator sees one message on the error stream — never a traceback: an
invalid configuration names every failure of the settings, an embedding model that cannot be
loaded is named by the model. A mistake on the command line ends the process with the exit code
2; any other failure at the start with the exit code 1. See
[Getting Started](getting-started.md#when-the-start-fails) for the details.

## Sections

- [:material-play: Getting Started](getting-started.md) — launch and first request
- [:material-cog: Configuration](configuration.md) — CLI parameters, environment variables, and `.env` files
- [:material-api: REST API](rest-api.md) — HTTP endpoints
- [:material-tools: MCP Tools](mcp-tools.md) — tools for MCP clients
- [:material-database: Core Concepts](storage.md) — internal components