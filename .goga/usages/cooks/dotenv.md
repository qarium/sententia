# python-dotenv — Reading the Env File

## Purpose

`python-dotenv` reads the env file — `.env` or the file given by `--env-file` — with the
`SENTENTIA_*` variables. The configuration uses it to check the file before the settings are built:
the settings library reads the same file but reports neither a broken line nor an unknown name.

**Package:** `python-dotenv>=1.0.1` (checked against 1.0.1, 1.2.2 and 1.2.4)

## File Syntax

| Form                       | Meaning                                                          |
|----------------------------|------------------------------------------------------------------|
| `KEY=value`                | A value without quotes ends at the end of the line               |
| `KEY="text"`               | Double quotes keep a multi-line value; escape sequences are read |
| `KEY='text with "quotes"'` | Single quotes; the text is kept as it is                         |
| `# a comment`              | A line that starts with `#` is ignored                           |
| `export KEY=value`         | The prefix `export` is allowed                                   |
| `KEY=${OTHER}`             | The value of `OTHER` is substituted                              |

A multi-line value — the RAG prompt, for example — must be written in quotes. Without quotes only
the first line is read.

## Variable Interpolation

By default python-dotenv substitutes `${NAME}` in every value:

- Only the form `${NAME}` is substituted, with an optional default: `${NAME:-default}`. `$NAME`
  without braces stays as it is.
- An unknown name becomes an empty string.
- Quotes do not protect: substitution is applied to quoted and unquoted values alike.
- The only way to switch it off is `interpolate=False`.

A value that is free text — the RAG prompt template above all — must reach the service unchanged.
A `${...}` inside such a value is either preserved by reading the file with `interpolate=False`, or
the operator is told about it. A value is never altered silently.

```python
from dotenv import dotenv_values

substituted = dotenv_values(path, encoding="utf-8")
as_written = dotenv_values(path, encoding="utf-8", interpolate=False)
```

## What the Settings Library Does with the File

`pydantic-settings` reads the env file through `dotenv_values`, with interpolation on:

- A missing file is skipped without a message.
- A value of several lines written without quotes is read as its first line only. The other lines
  are parsed as statements of their own; those that cannot be parsed produce a warning in the
  logger of python-dotenv and are dropped.

None of this reaches the operator. Therefore the service checks the file itself before the settings
are built.

## Checking the File

The parser yields one binding per statement, with the line where the statement starts and an error
flag:

```python
from dotenv.parser import parse_stream

with open(path, encoding="utf-8") as stream:
    for binding in parse_stream(stream):
        if binding.error:
            raise ValueError(f"{path}:{binding.original.line}: cannot be parsed")
        # binding.key, binding.value
```

`Binding` has four fields: `key`, `value`, `original` and `error`. `original.line` is the number of
the line.

Rules of the service:

| Situation                                                                                     | Result                                                   |
|-----------------------------------------------------------------------------------------------|----------------------------------------------------------|
| The file given by `--env-file` does not exist or cannot be read                               | Start-up error naming the path                           |
| The default `.env` does not exist                                                             | Nothing happens                                          |
| A line cannot be parsed                                                                       | Start-up error naming the file and the line number       |
| A name with the settings prefix that is not a setting is found in the file or the environment | A warning at start listing the names; the service starts |

Secrets are never printed in these messages.

## Reference

- `dotenv_values(path, encoding="utf-8", interpolate=True)` — the file as a dictionary; `None` for
  a key without a value.
- `parse_stream(stream)` — the bindings with their line numbers, as read above.
- Python >=3.10.
