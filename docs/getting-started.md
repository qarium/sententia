# Getting Started

## Installation

Sententia needs Python 3.11 or newer.

Install Sententia and its dependencies:

```bash
pip install sententia
```

## Quick Start from .env

The service starts without arguments when the required settings come from the environment or the
`.env` file of the working directory:

```bash
# .env
SENTENTIA_DATA_DIR=/path/to/markdown/docs
SENTENTIA_LLM_PROTOCOL=openai
SENTENTIA_LLM_URL=https://api.openai.com
SENTENTIA_LLM_MODEL=gpt-4
SENTENTIA_LLM_TOKEN=sk-...
```

```bash
python -m sententia
```

Every argument on the command line remains available as an override — a value given there takes
precedence over the env file, the environment and the defaults.

## When the Start Fails

A failure at the start is reported as one message on the error stream — never as a traceback —
and the process ends with the exit code.

An invalid configuration names every failure, one per line:

```text
SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)
SENTENTIA_LLM_PROTOCOL: required (not set by CLI, environment or .env)
SENTENTIA_LLM_URL: required (not set by CLI, environment or .env)
SENTENTIA_LLM_MODEL: required (not set by CLI, environment or .env)
```

An embedding model that cannot be loaded is named by the model:

```text
embedding model 'missing/nope' cannot be loaded — check the name, the network access or the local path
```

Exit codes:

- `2` — a mistake on the command line, as the argument parser reports it;
- `1` — any other failure at the start: an invalid configuration, an index that cannot be built,
  a server that cannot start.

## Run with OpenAI

```bash
python -m sententia /path/to/markdown/docs \
  --llm-protocol openai \
  --llm-url https://api.openai.com \
  --llm-model gpt-4 \
  --llm-token sk-...
```

## Run with Ollama

Ollama works without an API key:

```bash
python -m sententia /path/to/markdown/docs \
  --llm-protocol ollama \
  --llm-url http://localhost:11434 \
  --llm-model llama3
```

## Run with Anthropic

```bash
python -m sententia /path/to/markdown/docs \
  --llm-protocol anthropic \
  --llm-url https://api.anthropic.com \
  --llm-model claude-3-sonnet \
  --llm-token sk-ant-...
```

## MCP Server Mode

Add the `--mcp` flag to start in MCP Server mode instead of REST API:

```bash
python -m sententia /path/to/markdown/docs \
  --llm-protocol ollama \
  --llm-url http://localhost:11434 \
  --llm-model llama3 \
  --mcp
```

## Configuration via .env file

Instead of passing all parameters via CLI, you can use a `.env` file:

```bash
# .env
SENTENTIA_LLM_PROTOCOL=ollama
SENTENTIA_LLM_URL=http://localhost:11434
SENTENTIA_LLM_MODEL=llama3
```

```bash
python -m sententia /path/to/markdown/docs
```

Use `--env-file` to specify a custom path:

```bash
python -m sententia /path/to/markdown/docs --env-file /path/to/config.env
```

See [Configuration](configuration.md) for all available environment variables and priority rules.

## First Request

After starting in REST mode:

### Search

```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "how to set up authentication", "top": 5}'
```

### Ask (RAG)

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"query": "how to set up authentication?"}'
```

### Files

```bash
curl http://localhost:8000/files/docs/auth.md
```