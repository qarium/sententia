# Quick Start

How the standalone service is started. For the operator who runs it.

Everything is configured through `SENTENTIA_*` variables and the env file. The command line is optional — every argument
only overrides the environment.

## From an Env File

Create `.env` in the working directory:

```bash
SENTENTIA_DATA_DIR=/path/to/markdown/docs
SENTENTIA_LLM_PROTOCOL=openai
SENTENTIA_LLM_URL=https://api.openai.com
SENTENTIA_LLM_MODEL=gpt-4
SENTENTIA_LLM_TOKEN=sk-...
```

Start without arguments:

```bash
sententia
```

The REST API is available at http://localhost:8000.

## With Ollama — No Token

```bash
SENTENTIA_DATA_DIR=/path/to/markdown/docs \
SENTENTIA_LLM_PROTOCOL=ollama \
SENTENTIA_LLM_URL=http://localhost:11434 \
SENTENTIA_LLM_MODEL=llama3 sententia
```

## Overrides on the Command Line

```bash
sententia /path/to/markdown/docs --llm-protocol openai --llm-url https://api.openai.com --llm-model gpt-4
sententia --mcp --port 9000
sententia --env-file /path/to/prod.env
```

Priority: command line > environment variables > env file > defaults.

## MCP Mode

```bash
sententia --mcp
```

The MCP server listens on `http://<host>:<port>/mcp`; `GET /health` answers on the same port.

## What You See

- Logs go to the error stream as JSON lines by default: the start record, `index loaded`, `index built` or `index rebuilt`,
  and one record per request.
- `GET /health` reports the state of the index — `status`, `last_save_error`, `chunks`, `stale`, `checked_at`.

## When the Start Fails

The message goes to the error stream, the exit code is 1, and there is no traceback:

```
SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)
SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama
```

A model that cannot be loaded stops the start the same way and names the model:

```
embedding model 'intfloat/multilingual-e5-small' cannot be loaded — check the name, the network access or the local path
```

A mistake on the command line ends with the code 2.

## Good to Know

- The index is checked every `SENTENTIA_REFRESH_INTERVAL` seconds — 60 by default — and rebuilt when the files changed.
- An unknown `SENTENTIA_*` variable produces a warning; the service starts.
- A file that cannot be read or decoded is skipped with a warning.
