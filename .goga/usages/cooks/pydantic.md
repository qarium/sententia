# Pydantic v2 — Data Validation and Serialization

## BaseSettings — Environment Variable and Env File Loading

The `pydantic-settings` package provides `BaseSettings` for models that load configuration values from environment variables and `.env` files:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="APP_",          # prefix for ENV variables
        env_file=".env",            # path to env file
        env_file_encoding="utf-8",
        extra="ignore",             # ignore unrecognized variables
    )

    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
```

The resolution order for configuration sources (highest priority first): constructor arguments > environment variables > env file > field defaults.

```python
# Environment: APP_HOST=127.0.0.1
config = AppConfig()
assert config.host == "127.0.0.1"

# Constructor argument takes precedence over environment variable
config = AppConfig(host="10.0.0.1")
assert config.host == "10.0.0.1"
```

To apply additional overrides beyond the standard resolution order, use a `model_validator` with `mode="before"` that merges a `cli_overrides` dict into the values:

```python
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="APP_",
        env_file=".env",
    )

    host: str = "0.0.0.0"
    port: int = 8000

    @model_validator(mode="before")
    @classmethod
    def apply_overrides(cls, values: dict) -> dict:
        overrides = values.pop("cli_overrides", None) or {}
        values.update(overrides)
        return values
```

```python
config = AppConfig(cli_overrides={"host": "192.168.1.1"})
assert config.host == "192.168.1.1"
```

---

## Models with kw_only and Default Values

```python
from pydantic import BaseModel, ConfigDict, Field

class SearchRequest(BaseModel):
    model_config = ConfigDict(kw_only=True)

    query: str = ""
    top: int = 5

class SearchResponse(BaseModel):
    model_config = ConfigDict(kw_only=True)

    results: list = Field(default_factory=list)
```

Default value conventions for field types:
- `str` fields default to `""` (empty string)
- `int` fields default to `0`
- `float` fields default to `0.0`
- `list` fields use `Field(default_factory=list)` — never assign `[]` directly to avoid the mutable default trap

## Field Types

```python
class DataModel(BaseModel):
    model_config = ConfigDict(kw_only=True)

    name: str = ""
    count: int = 0
    score: float = 0.0
    tags: list = Field(default_factory=list)
```

## Serialization

The `BaseModel` class exposes four methods for serialization and deserialization:

```python
# -> dict
d = model.model_dump()

# -> JSON string
j = model.model_dump_json()

# <- dict
m = Model.model_validate({"field": "value"})

# <- JSON string
m = Model.model_validate_json('{"field": "value"}')
```

---

## Validated Settings

Settings are checked when the configuration is created — before anything else happens. pydantic
collects every error of a model, so all of them are reported at once.

### Values

| Check                     | Means                                                                     |
|---------------------------|---------------------------------------------------------------------------|
| One of a fixed set        | `Literal["openai", "anthropic", "ollama"]`                                |
| A bound                   | `Field(default=3, ge=1)`, `Field(default=600, gt=0)`                      |
| A format                  | `field_validator` — an http(s) URL, a path that starts with `/`           |
| A relation between fields | `model_validator(mode="after")` — the overlap is less than the chunk size |

```python
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", extra="ignore")

    protocol: Literal["openai", "anthropic", "ollama"] = "openai"
    attempts: int = Field(default=3, ge=1)
    path: str = "/mcp"

    @field_validator("path")
    @classmethod
    def check_path(cls, value: str) -> str:
        if not value.startswith("/"):
            raise ValueError("expected a path that starts with /")

        return value

    @model_validator(mode="after")
    def check_attempts(self) -> "AppConfig":
        if self.protocol == "ollama" and self.attempts < 2:
            raise ValueError("expected at least 2 attempts for ollama")

        return self
```

### Required Settings

Required settings keep empty defaults, as the conventions require. Requiredness is a rule of
validation: an empty value means "not set".

```python
class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", env_ignore_empty=True)

    api_url: str = ""
    api_model: str = ""

    @model_validator(mode="after")
    def check_required(self) -> "AppConfig":
        missing = [name for name in ("api_url", "api_model") if not getattr(self, name)]

        if missing:
            raise ValueError(f"required: {', '.join(missing)}")

        return self
```

`env_ignore_empty=True` makes an environment variable with an empty value count as not set. A
setting that is required only for some other value — a token that only one protocol needs — is
checked in the same validator.

### Lists Given Through Commas

A complex field is read from the environment as JSON by default. A list written as comma-separated
values needs `NoDecode` and a validator that splits the string (pydantic-settings >=2.7):

```python
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import NoDecode


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", extra="ignore")

    exclude: Annotated[list[str], NoDecode] = Field(default_factory=list)

    @field_validator("exclude", mode="before")
    @classmethod
    def split_by_comma(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]

        return value
```

### All Errors at Once

A failed validation raises `ValidationError`; `errors()` lists every error with its field and its
message. Build one line per setting, in the order of the settings, in a fixed form: the variable
name, what is wrong, what is expected.

```python
try:
    config = AppConfig()
except ValidationError as exc:
    raise ConfigError("\n".join(format_error(error) for error in exc.errors())) from exc
```

- The variable name is the prefix and the field name in upper case: `APP_ATTEMPTS`.
- A line never shows the rejected value of a secret. A secret is declared with `Field(None, repr=False)`
  — `None` means "not set" — so that it stays out of the repr of the model as well.
- The caller decides how the text surfaces: the command line prints it to stderr and exits, the
  library raises one error carrying the same text.

### Unknown Variables

With `extra="ignore"` the model drops names it does not know. To warn about them, compare the names
that carry the prefix in the environment and in the env file with the fields of the model:
`AppConfig.model_fields`.