# CLI Arguments

How the command line of the service is read. For the code that starts the standalone service and for anyone who runs
it from a terminal.

Every argument is optional: the service starts without arguments when the required settings come from the environment
or the env file. An argument that is given overrides the other sources. No flag exists for any other setting — those
come from `SENTENTIA_*` variables or the env file.

## Parsing

```python
from sententia.cli import parse_cli_args

result = parse_cli_args()           # reads sys.argv
result = parse_cli_args(["--mcp"])  # reads the provided list
```

## Result — ParseCliResult

| Property       | Type           | Given by        | Meaning when None                       |
|----------------|----------------|-----------------|----------------------------------------|
| `data_dir`     | `str \| None`  | positional      | The setting decides                     |
| `env_file`     | `str \| None`  | `--env-file`    | The default env file `.env` is read     |
| `index_path`   | `str \| None`  | `--index-path`  | The setting decides                     |
| `llm_protocol` | `str \| None`  | `--llm-protocol`| The setting decides                     |
| `llm_url`      | `str \| None`  | `--llm-url`     | The setting decides                     |
| `llm_model`    | `str \| None`  | `--llm-model`   | The setting decides                     |
| `llm_token`    | `str \| None`  | `--llm-token`   | The environment or the env file is read |
| `mcp`          | `bool \| None` | `--mcp`         | The setting decides                     |
| `host`         | `str \| None`  | `--host`        | The setting decides                     |
| `port`         | `int \| None`  | `--port`        | The setting decides                     |

## Arguments

| Argument         | Kind       | Values                          |
|------------------|------------|---------------------------------|
| `data_dir`       | positional | path to the directory with the files |
| `--env-file`     | option     | path to the env file            |
| `--index-path`   | option     | path to the index file          |
| `--llm-protocol` | option     | `openai`, `anthropic`, `ollama` |
| `--llm-url`      | option     | base URL of the LLM API         |
| `--llm-model`    | option     | model identifier                |
| `--llm-token`    | option     | API key                         |
| `--mcp`          | flag       | run as an MCP server            |
| `--host`         | option     | bind address                    |
| `--port`         | option     | port number                     |

## Handing the Values to the Configuration

The result goes to the configuration as overrides. A value that is None is ignored there — it never overrides the
environment or the env file:

```python
from sententia.config import SententiaConfig

config = SententiaConfig(
    env_file=result.env_file,
    cli_overrides={
        "data_dir": result.data_dir,
        "index_path": result.index_path,
        "llm_protocol": result.llm_protocol,
        "llm_url": result.llm_url,
        "llm_model": result.llm_model,
        "llm_token": result.llm_token,
        "mcp": result.mcp,
        "host": result.host,
        "port": result.port,
    },
)
```

## Mistakes on the Command Line

An unknown option, a value of a wrong type or a protocol outside the allowed ones is reported by the parser, and the
program ends with the code 2. A setting that is missing or invalid is reported by the configuration instead — with the
code 1.

## Running

```bash
sententia                        # everything comes from .env
sententia --mcp                  # MCP server instead of the REST API
sententia /data/docs --port 9000 # two overrides
```
