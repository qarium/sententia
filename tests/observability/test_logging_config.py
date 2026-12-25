from __future__ import annotations

import logging

import pytest
from sententia.observability import TextFormatter, apply_logging_config, build_logging_config


class TestLoggingConfigContract:
    """Tests of the module under test."""

    @pytest.mark.parametrize(
        ("log_format", "formatter"),
        [
            ("json", "sententia.observability.records.JsonFormatter"),
            ("text", "sententia.observability.records.TextFormatter"),
        ],
    )
    def test_build_logging_config_selects_formatter_by_format(self, log_format, formatter) -> None:
        config = build_logging_config("WARNING", log_format)

        assert config["version"] == 1
        assert config["disable_existing_loggers"] is False
        assert config["formatters"]["service"]["()"] == formatter
        assert config["handlers"]["stderr"] == {
            "class": "logging.StreamHandler",
            "formatter": "service",
            "stream": "ext://sys.stderr",
        }
        assert config["loggers"]["sententia"] == {"handlers": ["stderr"], "level": "WARNING", "propagate": False}
        assert config["root"] == {"handlers": ["stderr"], "level": "WARNING"}


class TestLoggingConfig:
    """Tests of the module under test."""

    def test_build_logging_config_keeps_third_party_at_warning(self) -> None:
        config = build_logging_config("DEBUG", "json")

        third_party = {name: entry for name, entry in config["loggers"].items() if name != "sententia"}
        assert set(third_party) == {
            "dotenv",
            "httpx",
            "httpx2",
            "mcp",
            "sentence_transformers",
            "transformers",
            "uvicorn",
        }
        assert all(
            entry == {"handlers": ["stderr"], "level": "WARNING", "propagate": False} for entry in third_party.values()
        )

    @pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
    def test_build_logging_config_accepts_every_level(self, level) -> None:
        assert build_logging_config(level, "json")["loggers"]["sententia"]["level"] == level

    def test_apply_logging_config_formats_every_logger(self, restore_logging, capsys) -> None:
        apply_logging_config(build_logging_config("INFO", "json"))
        logging.getLogger("sententia.demo").info("service event", extra={"answer": 42})
        logging.getLogger("sententia.demo").debug("hidden by the level")
        logging.getLogger("third.party").warning("shown warning")
        logging.getLogger("third.party").info("hidden third party")

        lines = [line for line in capsys.readouterr().err.splitlines() if line]
        assert len(lines) == 2
        assert all(line.startswith('{"time": ') for line in lines)
        assert [__import__("json").loads(line)["message"] for line in lines] == ["service event", "shown warning"]

    def test_apply_logging_config_selects_the_text_form(self, restore_logging, capsys) -> None:
        apply_logging_config(build_logging_config("DEBUG", "text"))
        logging.getLogger("sententia.demo").debug("debug event", extra={"query": "x"})

        (line,) = [line for line in capsys.readouterr().err.splitlines() if line]
        assert line.endswith(" DEBUG sententia.demo: debug event query='x'")

    @pytest.mark.parametrize("level", ["info", "WARN", "", "VERBOSE"])
    def test_build_logging_config_rejects_unknown_level(self, level) -> None:
        with pytest.raises(ValueError, match="unknown log level"):
            build_logging_config(level, "json")

    @pytest.mark.parametrize("log_format", ["JSON", "plain", ""])
    def test_build_logging_config_rejects_unknown_format(self, log_format) -> None:
        with pytest.raises(ValueError, match="unknown log format"):
            build_logging_config("INFO", log_format)

    def test_apply_logging_config_repeated_call_replaces_previous(self, restore_logging) -> None:
        apply_logging_config(build_logging_config("DEBUG", "json"))
        logging.getLogger("sententia.demo.extra").info("creates a logger")

        apply_logging_config(build_logging_config("ERROR", "text"))

        service = logging.getLogger("sententia")
        assert logging.getLevelName(service.level) == "ERROR"
        assert len(service.handlers) == 1
        assert isinstance(service.handlers[0].formatter, TextFormatter)
        assert service.propagate is False
        assert logging.getLogger("sententia.demo.extra").handlers == []
        assert logging.getLevelName(logging.getLogger("sententia.demo.extra").level) == "NOTSET"
        assert logging.getLevelName(logging.root.level) == "WARNING"

    def test_apply_logging_config_keeps_loggers_created_before(self, restore_logging) -> None:
        existing = logging.getLogger("sententia.created.early")

        apply_logging_config(build_logging_config("INFO", "json"))

        assert existing.disabled is False
        assert existing.isEnabledFor(logging.INFO)
