"""Configuration of the service.

This module holds every setting of the service — the only place where a value is read from the
environment, the env file or the command line.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlparse

from dotenv.parser import parse_stream
from pydantic import Field, ModelWrapValidatorHandler, PrivateAttr, TypeAdapter, ValidationError, model_validator
from pydantic_settings import BaseSettings, NoDecode, PydanticBaseSettingsSource, SettingsConfigDict

from .errors import SententiaConfigError

ENV_PREFIX = "SENTENTIA_"
DEFAULT_ENV_FILE = ".env"
LIST_FIELDS = ("exclude_dir_suffixes", "mcp_icons")
EMPTY_IS_THE_SETTING = ("passage_prefix", "query_prefix")
REQUIRED_MESSAGE = "required (not set by CLI, environment or .env)"

BOOLEAN_ADAPTER = TypeAdapter(bool)
INTEGER_ADAPTER = TypeAdapter(int)
NUMBER_ADAPTER = TypeAdapter(float)
PLACEHOLDER = re.compile(r"(?<!\$)\{([A-Za-z_][A-Za-z0-9_]*)\}")
PROMPT_PLACEHOLDERS = ("context", "query", "fallback")
REQUIRED_PROMPT_PLACEHOLDERS = ("context", "query")
PROTOCOLS = ("openai", "anthropic", "ollama")
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
LOG_FORMATS = ("json", "text")

DEFAULT_PROMPT_TEMPLATE = """Используй следующий контекст, чтобы ответить на вопрос:
<context>
{context}
</context>

Вопрос:
<question>
{query}
</question>

Если предоставленный контекст недостаточен для ответа на вопрос — ответь "{fallback}".
Отвечай на языке вопроса."""

DEFAULT_NO_ANSWER = "Недостаточно данных для ответа на данный вопрос"

DEFAULT_MCP_INSTRUCTIONS = (
    "Use search first to find relevant passages in the knowledge base. Then use ask to answer the user's question "
    "from those passages. Use files to read a full source page by its path from the results of search or ask. "
    "Answer in the language of the user's question."
)

CheckFunction = Callable[[Any, dict[str, Any]], "tuple[Any, str | None]"]


def _failure(variable: str, value: Any, expected: str) -> str:
    """One failure line in the fixed form: the name of the variable, what is wrong, what is expected."""
    return f"{variable}: {value} — expected {expected}"


def _required_line(variable: str) -> str:
    """The failure line of a setting that is not set."""
    return f"{variable}: {REQUIRED_MESSAGE}"


def _not_set(value: Any) -> bool:
    """Whether a value of a setting is missing: nothing or an empty text."""
    return value is None or value == ""


def _is_http_url(value: Any) -> bool:
    """Whether a value is an http or https URL with a host."""
    if not isinstance(value, str):
        return False

    parts = urlparse(value)
    return parts.scheme in ("http", "https") and parts.netloc != ""


def _split_by_comma(value: Any) -> Any:
    """Split a comma-separated string into its items; nothing or an empty text gives None."""
    if not isinstance(value, str):
        return value
    if value.strip() == "":
        return None

    return [item.strip() for item in value.split(",") if item.strip()]


def _checked_whole_number(
    variable: str, value: Any, expected: str, minimum: int, maximum: int | None
) -> tuple[Any, str | None]:
    """Parse a whole number the way pydantic parses it and keep it inside its range."""
    if isinstance(value, bool):
        return value, _failure(variable, value, expected)
    try:
        number = INTEGER_ADAPTER.validate_python(value)
    except ValidationError:
        return value, _failure(variable, value, expected)
    if number < minimum or (maximum is not None and number > maximum):
        return value, _failure(variable, value, expected)

    return number, None


def _keep(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """A setting without a rule of its own: any value of its type is accepted."""
    return value, None


def _check_required(variable: str) -> CheckFunction:
    """A setting that must not be empty."""

    def check(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
        if _not_set(value):
            return value, _required_line(variable)

        return value, None

    return check


def _check_boolean(variable: str) -> CheckFunction:
    """A setting that must be a boolean in one of the forms pydantic accepts."""

    def check(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
        try:
            return BOOLEAN_ADAPTER.validate_python(value), None
        except ValidationError:
            return value, _failure(variable, value, "true or false")

    return check


def _check_url(variable: str) -> CheckFunction:
    """A setting that must be an http or https URL."""

    def check(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
        if _is_http_url(value):
            return value, None

        return value, _failure(variable, value, "an http or https URL")

    return check


def _check_whole_number(variable: str, expected: str, minimum: int, maximum: int | None) -> CheckFunction:
    """A setting that must be a whole number inside its range."""

    def check(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
        return _checked_whole_number(variable, value, expected, minimum, maximum)

    return check


def _check_data_dir(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The directory of the knowledge base must be set and must exist."""
    if _not_set(value):
        return value, _required_line("SENTENTIA_DATA_DIR")
    if not (isinstance(value, str) and Path(value).is_dir()):
        return value, _failure("SENTENTIA_DATA_DIR", value, "an existing directory")

    return value, None


def _check_index_path(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The file of the persisted index: nothing or a path."""
    return (None if value in (None, "") else value), None


def _check_llm_protocol(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The protocol of the LLM API must be set and must be one of the protocols of the service."""
    if _not_set(value):
        return value, _required_line("SENTENTIA_LLM_PROTOCOL")
    if value not in PROTOCOLS:
        return value, _failure("SENTENTIA_LLM_PROTOCOL", f"'{value}'", "one of: " + ", ".join(PROTOCOLS))

    return value, None


def _check_llm_token(value: Any, resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The key of the LLM API: required for the protocol "anthropic"; a value that is not text is never shown."""
    if isinstance(value, str) and value:
        return value, None
    if resolved.get("llm_protocol") == "anthropic" and _not_set(value):
        return value, _failure("SENTENTIA_LLM_TOKEN", "required for anthropic", "an API key")
    if not _not_set(value):
        return value, _failure("SENTENTIA_LLM_TOKEN", "invalid type", "an API key")

    return value, None


def _check_chunk_overlap(value: Any, resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The overlap must be 0 or greater and, when the chunk size passes its own check, less than the chunk size."""
    expected = "a whole number, 0 or greater, less than the chunk size"
    typed, failure = _checked_whole_number("SENTENTIA_CHUNK_OVERLAP", value, expected, 0, None)
    if failure is not None:
        return typed, failure
    if "chunk_size" in resolved and typed >= resolved["chunk_size"]:
        return typed, _failure("SENTENTIA_CHUNK_OVERLAP", typed, "a value less than the chunk size")

    return typed, None


def _check_mcp_icons(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The icons of the server: nothing, or a list of http or https URLs."""
    if value is None:
        return None, None
    if not isinstance(value, list):
        return value, _failure("SENTENTIA_MCP_ICONS", value, "a comma-separated list of http or https URLs")
    for item in value:
        if not _is_http_url(item):
            return value, _failure("SENTENTIA_MCP_ICONS", item, "http or https URLs")

    return value or None, None


def _check_mcp_path(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The path of the MCP endpoint must start with "/\"."""
    if isinstance(value, str) and value.startswith("/"):
        return value, None

    return value, _failure("SENTENTIA_MCP_PATH", value, "a path that starts with /")


def _check_rag_prompt(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The template of the prompt: a typo is reported first, then a missing placeholder."""
    found = PLACEHOLDER.findall(value)
    for name in found:
        if name not in PROMPT_PLACEHOLDERS:
            return value, f"SENTENTIA_RAG_PROMPT: {{{name}}} is not a placeholder — expected {{context}} and {{query}}"
    for name in REQUIRED_PROMPT_PLACEHOLDERS:
        if name not in found:
            return value, f"SENTENTIA_RAG_PROMPT: {{{name}}} is missing — expected {{context}} and {{query}}"

    return value, None


def _check_llm_timeout(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The timeout of the LLM request must be a number greater than 0."""
    expected = "a number of seconds greater than 0"
    if isinstance(value, bool):
        return value, _failure("SENTENTIA_LLM_TIMEOUT", value, expected)
    try:
        seconds = NUMBER_ADAPTER.validate_python(value)
    except ValidationError:
        return value, _failure("SENTENTIA_LLM_TIMEOUT", value, expected)
    if seconds <= 0:
        return value, _failure("SENTENTIA_LLM_TIMEOUT", value, expected)

    return seconds, None


def _check_llm_max_tokens(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The limit of tokens: nothing, or a whole number greater than 0."""
    if value is None:
        return None, None

    return _checked_whole_number("SENTENTIA_LLM_MAX_TOKENS", value, "a whole number greater than 0", 1, None)


def _check_log_level(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The level of the logs must be one of the levels of the standard library."""
    if value in LOG_LEVELS:
        return value, None

    return value, _failure("SENTENTIA_LOG_LEVEL", f"'{value}'", "one of: " + ", ".join(LOG_LEVELS))


def _check_log_format(value: Any, _resolved: dict[str, Any]) -> tuple[Any, str | None]:
    """The form of the logs must be one of the forms of the service."""
    if value in LOG_FORMATS:
        return value, None

    return value, _failure("SENTENTIA_LOG_FORMAT", f"'{value}'", "one of: " + ", ".join(LOG_FORMATS))


CHECKS: dict[str, CheckFunction] = {
    "data_dir": _check_data_dir,
    "index_path": _check_index_path,
    "llm_protocol": _check_llm_protocol,
    "llm_url": _check_required("SENTENTIA_LLM_URL"),
    "llm_model": _check_required("SENTENTIA_LLM_MODEL"),
    "llm_token": _check_llm_token,
    "mcp": _check_boolean("SENTENTIA_MCP"),
    "host": _keep,
    "port": _check_whole_number("SENTENTIA_PORT", "a number from 1 to 65535", 1, 65535),
    "refresh_interval": _check_whole_number(
        "SENTENTIA_REFRESH_INTERVAL", "a whole number of seconds, 0 or greater", 0, None
    ),
    "index_code_blocks": _check_boolean("SENTENTIA_INDEX_CODE_BLOCKS"),
    "chunk_size": _check_whole_number("SENTENTIA_CHUNK_SIZE", "a whole number greater than 0", 1, None),
    "chunk_overlap": _check_chunk_overlap,
    "embedder_model": _check_required("SENTENTIA_EMBEDDER_MODEL"),
    "passage_prefix": _keep,
    "query_prefix": _keep,
    "exclude_dir_suffixes": _keep,
    "mcp_title": _check_required("SENTENTIA_MCP_TITLE"),
    "mcp_instructions": _check_required("SENTENTIA_MCP_INSTRUCTIONS"),
    "mcp_website_url": _check_url("SENTENTIA_MCP_WEBSITE_URL"),
    "mcp_icons": _check_mcp_icons,
    "mcp_json_response": _check_boolean("SENTENTIA_MCP_JSON_RESPONSE"),
    "mcp_stateless_http": _check_boolean("SENTENTIA_MCP_STATELESS_HTTP"),
    "mcp_path": _check_mcp_path,
    "ask_top": _check_whole_number("SENTENTIA_ASK_TOP", "a whole number, 1 or greater", 1, None),
    "rag_prompt": _check_rag_prompt,
    "rag_no_answer": _check_required("SENTENTIA_RAG_NO_ANSWER"),
    "llm_timeout": _check_llm_timeout,
    "llm_max_tokens": _check_llm_max_tokens,
    "llm_attempts": _check_whole_number("SENTENTIA_LLM_ATTEMPTS", "a whole number, 1 or greater", 1, None),
    "log_level": _check_log_level,
    "log_format": _check_log_format,
}


def _collect_binding(binding: Any, path: str, values: dict[str, str], failures: list[str], unknown: list[str]) -> None:
    """Put one binding of the env file in its place: a value of a setting, a failure line or an unknown name."""
    if binding.error:
        failures.append(f"{path}: line {binding.original.line} cannot be parsed — expected NAME=value lines")
        return
    if not binding.key or not binding.key.upper().startswith(ENV_PREFIX):
        return

    field = binding.key[len(ENV_PREFIX) :].lower()
    value = binding.value or ""
    if field in CHECKS:
        if value or field in EMPTY_IS_THE_SETTING:
            values[field] = value
    else:
        unknown.append(binding.key)


def read_env_file(env_file: str | None) -> tuple[dict[str, str], list[str], list[str]]:
    """Read the env file once, as written: no value of the file is substituted into another value.

    Args:
        env_file: Path to the env file. None or an empty path means the file ".env" of the working directory.

    Returns:
        The values of the settings found in the file under their field names, one failure line per line that
        does not parse and for a file that cannot be read or is not UTF-8, and the names with the prefix that
        are not settings.
    """
    path = env_file or DEFAULT_ENV_FILE
    values: dict[str, str] = {}
    failures: list[str] = []
    unknown: list[str] = []
    try:
        with Path(path).open(encoding="utf-8") as stream:
            for binding in parse_stream(stream):
                _collect_binding(binding, path, values, failures, unknown)
    except OSError as error:
        if not env_file:
            return values, failures, unknown

        failures.append(f"{path}: cannot be read ({error.strerror}) — expected an existing, readable env file")
    except UnicodeDecodeError:
        failures.append(f"{path}: cannot be read as UTF-8 — expected a UTF-8 env file")

    return values, failures, unknown


class SententiaConfig(BaseSettings):
    """Configuration of the service — thirty-two settings resolved from four sources.

    The sources, from the highest priority down: values given in code and in `cli_overrides`, environment
    variables with the prefix `SENTENTIA_`, the env file, the built-in defaults. A configuration is complete
    and valid when it is created: an invalid one raises `SententiaConfigError` and is never handed to the service.

    Attributes:
        data_dir: Directory with the Markdown files of the knowledge base. Required; an existing directory.
        index_path: File of the persisted index. None — the index lives in memory and is never saved.
        llm_protocol: Protocol of the LLM API. Required; one of "openai", "anthropic", "ollama".
        llm_url: Base URL of the LLM API without the version of the path. Required.
        llm_model: Identifier of the LLM model. Required.
        llm_token: Key of the LLM API. Required for "anthropic". A secret — it is never printed.
        mcp: Mode of the service: True — MCP server, False — REST API.
        host: Address the server binds to.
        port: Port of the server; from 1 to 65535.
        refresh_interval: Seconds between the checks of the index in the background; 0 — no check.
        index_code_blocks: Whether fenced code blocks stay in the indexed text.
        chunk_size: Number of characters of a chunk; greater than 0.
        chunk_overlap: Characters two neighbouring chunks share; 0 or greater, less than the chunk size.
        embedder_model: Name of the embedding model on the Hugging Face Hub, or a local path.
        passage_prefix: Text put before every indexed chunk. It may be empty — then no prefix is put.
        query_prefix: Text put before every query. It may be empty — then no prefix is put.
        exclude_dir_suffixes: Suffixes of directory names left out of the knowledge base with their content.
        mcp_title: Title of the server shown to an MCP client.
        mcp_instructions: Instructions for the model that uses the MCP server.
        mcp_website_url: Website of the server; an http or https URL.
        mcp_icons: URLs of the icons of the server; each an http or https URL. None — no icons.
        mcp_json_response: Whether the MCP endpoint answers with JSON instead of a stream of events.
        mcp_stateless_http: Whether every request to the MCP endpoint stands alone, without a session.
        mcp_path: Path of the MCP endpoint; it starts with "/".
        ask_top: Number of context chunks passed to the LLM when a request does not set one; 1 or greater.
        rag_prompt: Template of the prompt with the placeholders {context}, {query} and the optional {fallback}.
        rag_no_answer: Text given instead of an answer when the knowledge base has no data.
        llm_timeout: Seconds the service waits for the answer of the LLM; greater than 0.
        llm_max_tokens: Maximum number of tokens of the LLM answer. None — the default of the provider in use.
        llm_attempts: Maximum number of attempts of one LLM request; 1 or greater.
        log_level: Level of the logs of the service — one of DEBUG, INFO, WARNING, ERROR, CRITICAL.
        log_format: Form of the logs — "json" or "text".
    """

    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, extra="ignore")

    data_dir: str = ""
    index_path: str | None = None
    llm_protocol: str = ""
    llm_url: str = ""
    llm_model: str = ""
    llm_token: str | None = Field(default=None, repr=False)
    mcp: bool = False
    host: str = "0.0.0.0"
    port: int = 8000
    refresh_interval: int = 60
    index_code_blocks: bool = True
    chunk_size: int = 600
    chunk_overlap: int = 60
    embedder_model: str = "intfloat/multilingual-e5-base"
    passage_prefix: str = "passage: "
    query_prefix: str = "query: "
    exclude_dir_suffixes: Annotated[list[str], NoDecode] = Field(default_factory=list)
    mcp_title: str = "Sententia"
    mcp_instructions: str = DEFAULT_MCP_INSTRUCTIONS
    mcp_website_url: str = "https://qarium.github.io/sententia/"
    mcp_icons: Annotated[list[str] | None, NoDecode] = None
    mcp_json_response: bool = True
    mcp_stateless_http: bool = True
    mcp_path: str = "/mcp"
    ask_top: int = 10
    rag_prompt: str = DEFAULT_PROMPT_TEMPLATE
    rag_no_answer: str = DEFAULT_NO_ANSWER
    llm_timeout: float = 30.0
    llm_max_tokens: int | None = None
    llm_attempts: int = 3
    log_level: str = "INFO"
    log_format: str = "json"

    _unknown_variables: list[str] = PrivateAttr(default_factory=list)

    def __init__(
        self,
        env_file: str | None = None,
        cli_overrides: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        """Initialize the configuration from all four sources.

        Args:
            env_file: Path to the env file. None — the file ".env" of the working directory, when it exists.
            cli_overrides: Values given on the command line by field name. Only a value that is set takes part.
            **kwargs: Values given in code by field name.
        """
        values, failures, unknown = read_env_file(env_file)
        super().__init__(
            **kwargs,
            _env_file_values=values,
            _env_file_failures=failures,
            _env_file_unknown=unknown,
            cli_overrides=cli_overrides,
        )

    @classmethod
    def settings_customise_sources(
        cls,
        _settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        **_other: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Put the sources in the order of their priority: values in code over the environment over the env file.

        Returns:
            The init source, the environment source and the source of the values read from the env file.
        """
        return init_settings, env_settings, lambda: init_settings.init_kwargs.get("_env_file_values", {})

    @model_validator(mode="wrap")
    @classmethod
    def _resolve(cls, values: Any, handler: ModelWrapValidatorHandler) -> SententiaConfig:
        """Resolve every setting from the merged values and check it.

        Args:
            values: The values merged from the sources in the order of their priority.
            handler: The next validator of the model.

        Returns:
            The configuration with every setting checked.

        Raises:
            SententiaConfigError: When the env file or a setting fails its check.
        """
        merged = dict(values)
        env_file_failures = merged.pop("_env_file_failures", [])
        env_file_unknown = merged.pop("_env_file_unknown", [])
        overrides = merged.pop("cli_overrides", None) or {}
        for name, value in overrides.items():
            if value is not None:
                merged[name] = value

        for name in LIST_FIELDS:
            merged[name] = _split_by_comma(merged.get(name))

        resolved: dict[str, Any] = {}
        failures = list(env_file_failures)
        for name, check in CHECKS.items():
            value = merged.get(name)
            if value is None or (value == "" and name not in EMPTY_IS_THE_SETTING):
                value = cls.model_fields[name].get_default(call_default_factory=True)
            typed, failure = check(value, resolved)
            if failure is None:
                resolved[name] = typed
            else:
                failures.append(failure)
        if failures:
            raise SententiaConfigError("\n".join(failures))

        known = {name.upper() for name in cls.model_fields}
        names = {item for item in os.environ if item.upper().startswith(ENV_PREFIX)}
        names.update(env_file_unknown)
        model = handler(resolved)
        model._unknown_variables = sorted(item for item in names if item[len(ENV_PREFIX) :].upper() not in known)
        return model

    @property
    def unknown_variables(self) -> list[str]:
        """Names with the prefix SENTENTIA_ found in the environment or in the env file that are not settings."""
        return self._unknown_variables
