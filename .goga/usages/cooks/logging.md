# Logging — Standard `logging` the Project's Way

## Purpose

The service logs through the standard library only: `logging` with a JSON formatter and a text
formatter written in this project. No third-party logging package is used — uvicorn and the MCP SDK
emit standard records, and a formatter is what gives all of them one shape.

This practice is for every cell that logs: domain cells for their own events, adapters for request
records, the application container and the entry point.

**Library:** `logging` and `logging.config` of the standard library. No dependency is added.

## Loggers

```python
import logging

logger = logging.getLogger(__name__)
```

- Logger names follow the module names, so the loggers of the service are `sententia.*`.
- The log level set from the configuration acts on the loggers `sententia*` only. Third-party
  loggers stay at WARNING.
- Third-party loggers that matter here: `uvicorn.error`, `uvicorn.access`, `mcp.*`, `httpx`,
  `transformers`, `sentence_transformers`.
- The log format acts on the whole process.

## Contextual Metadata

Pass context through `extra`. The formatter turns every key into a field of the record:

```python
logger.info(
    "search completed",
    extra={"operation": "search", "top": 10, "results": 3, "duration_ms": 42},
)
```

- A key must not collide with the attributes of `LogRecord` — `message`, `asctime`, `args`, `name`,
  `levelno`, `created`, `exc_info` and the others. `logging` raises a `KeyError` on a collision.
- Secrets are never logged: the LLM token does not appear at any level.
- Messages are lowercase, in concise operational wording, with a stable event name per event.

## Formatters

Two formatters belong to the project, both on `logging.Formatter`. Fields that came through `extra`
are told apart by the standard attributes of a record:

```python
import json
import logging
from datetime import UTC, datetime

STANDARD_ATTRIBUTES = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        context = {key: value for key, value in record.__dict__.items() if key not in STANDARD_ATTRIBUTES}
        payload.update(context)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False, default=str)
```

- **JSON formatter** — the default. One JSON object per record: the fixed fields `time`, `level`,
  `logger`, `message`; one field per key of `extra`; the text of an exception with its traceback as
  a field of its own. Values that have no JSON form are written with `str`.
- **Text formatter** — for development. One readable line per record with the same information.

## Events and Levels

Log levels reflect operational importance and the reaction a record needs.

| Level   | Events of the service                                                                                                                                    |
|---------|----------------------------------------------------------------------------------------------------------------------------------------------------------|
| DEBUG   | Query text; the score of the best search result; request and response details                                                                            |
| INFO    | Start and stop; index built, loaded or rebuilt; an obsolete metadata file found next to the index; results of background staleness checks; every request |
| WARNING | Skipped file that cannot be read; repeated LLM request; unknown variable; discarded rebuild; non-empty index replaced by an empty one                    |
| ERROR   | Failed index save; unhandled request error                                                                                                               |

## Configuration

A logging configuration is a dictionary for `logging.config.dictConfig`:

```python
import logging.config

logging.config.dictConfig(
    {
        "version": 1,
        "disable_existing_loggers": False,
        # the class of the project's JSON formatter
        "formatters": {"json": {"()": "myapp.logging.JsonFormatter"}},
        "handlers": {"stderr": {"class": "logging.StreamHandler", "formatter": "json"}},
        "loggers": {
            "sententia": {"handlers": ["stderr"], "level": "INFO"},
            "uvicorn": {"handlers": ["stderr"], "level": "WARNING"},
            "mcp": {"handlers": ["stderr"], "level": "WARNING"},
        },
    }
)
```

| Key          | Content                                                                 |
|--------------|-------------------------------------------------------------------------|
| `version`    | Always `1`                                                              |
| `formatters` | One entry per formatter; `"()"` names the class                         |
| `handlers`   | Where the records go — a stream handler for the service                 |
| `loggers`    | The level of the loggers of the service; third-party loggers at WARNING |

Rules:

- The configuration is applied once, before the server starts.
- A configuration passed by the host to the application container applies to the whole process —
  the web server and the MCP SDK included — so everything has one format.
- When no configuration is passed, the service leaves logging untouched. Then uvicorn and the MCP
  SDK must be kept from configuring logging themselves: uvicorn is started with `log_config=None`,
  the MCP server is created with `log_level=None`.
- The standalone service takes its log level and log format from the environment.

## Records of the Servers

- uvicorn writes an access line for every request at INFO. With one format in the process these
  lines duplicate the request records of the adapters. In REST mode the access log is switched off
  with uvicorn's own `access_log` parameter, independently of the logging configuration. In MCP
  mode the SDK starts uvicorn itself and does not pass that parameter: there the configuration
  applied to the process is what keeps the lines away — the logger `uvicorn.access` stays at
  WARNING, as every third-party logger, or without handlers.
- An unhandled exception in a REST handler is logged by uvicorn at ERROR with a traceback.
- An unexpected exception in an MCP tool is logged by the MCP SDK at ERROR with a traceback.

## Testing

Use the `caplog` fixture of pytest: set the level, call the code, read `caplog.records`. The fields
passed through `extra` are attributes of the record.
