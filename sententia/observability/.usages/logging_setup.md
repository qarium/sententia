# Logging Setup

How the logs of the service get one shape. For the code that starts the service — the entry point of the standalone
service or a host that embeds Sententia as a library.

The cell offers two formatters, a builder of the logging configuration and the routine that applies it. Everything is
standard `logging`: no third-party logging package.

## Formatters

| Formatter       | Form                        | Used for    |
|-----------------|-----------------------------|-------------|
| `JsonFormatter` | One JSON object per record  | The default |
| `TextFormatter` | One readable line per record| Development |

Every record carries the fixed fields `time`, `level`, `logger` and `message`, one field per contextual value and —
for a record with an exception — the text of the exception with its traceback.

```json
{"time": "2026-12-24T16:33:14+00:00", "level": "INFO", "logger": "sententia.index.indexer", "message": "index loaded", "files": 12, "chunks": 156}
```

## Configuring the Logs of the Standalone Service

Build the configuration from the log level and the log format, then apply it once — before the first component is
created, so that the records of the start-up already have the service's form.

```python
from sententia.observability import apply_logging_config, build_logging_config

config = build_logging_config(level="INFO", log_format="json")
apply_logging_config(config)
```

| Argument     | Values                                          | Meaning                                  |
|--------------|-------------------------------------------------|------------------------------------------|
| `level`      | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` | Level of the loggers of the service      |
| `log_format` | `json`, `text`                                  | Form of the records in the whole process |

The configuration applies to the whole process: the web server and the MCP SDK write their records in the same form.
The level acts on the loggers of the service (`sententia.*`) only; third-party loggers stay at WARNING.

## Passing a Configuration as a Host

A host that embeds the service keeps control of its own logging. It applies its own configuration — the one built
above or any dictionary for the standard `logging.config.dictConfig` — and passes it to the application container
when the server starts:

```python
app.run(host="127.0.0.1", port=8000, logging_config=config)
```

When nothing is passed, the service leaves the logging of the process untouched.

## Rules

- A configuration is applied once, before the server starts.
- Contextual values travel through `extra`; a key must not collide with the attributes of a log record (`message`,
  `asctime`, `args`, `name`, `levelno`, `created`, `exc_info`).
- A secret never appears in a record: the LLM token is not logged at any level.
