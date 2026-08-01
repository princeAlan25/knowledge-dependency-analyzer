"""Structured logging configuration, applied once at startup.

The tracer's log is the audit trail that makes a halt explainable, so it has to be machine
readable in anything that is not a terminal. JSON in production, human-readable when a person
is watching.
"""

import logging
import sys

import structlog


def configure_logging(level: int = logging.INFO, force_console: bool = False) -> None:
    renderer: structlog.types.Processor = (
        structlog.dev.ConsoleRenderer()
        if force_console or sys.stderr.isatty()
        else structlog.processors.JSONRenderer()
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        cache_logger_on_first_use=True,
    )
