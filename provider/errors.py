"""Stable, redacted failure codes for all model-visible tool errors."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import TYPE_CHECKING

from fastmcp.exceptions import ToolError

if TYPE_CHECKING:
    from music_assistant_models.errors import MusicAssistantError


class ToolFailureCode(StrEnum):
    """Finite public error vocabulary shared by meta-tools and MCP Apps."""

    AUTHENTICATION_REQUIRED = "authentication_required"
    NOT_FOUND_OR_FORBIDDEN = "not_found_or_forbidden"
    INVALID_ARGUMENTS = "invalid_arguments"
    CONFIRMATION_REQUIRED = "confirmation_required"
    OPERATION_CANCELLED = "operation_cancelled"
    CATALOG_CHANGED = "catalog_changed"
    EXECUTION_TIMEOUT = "execution_timeout"
    EXECUTION_FAILED = "execution_failed"
    RESPONSE_TOO_LARGE = "response_too_large"


def tool_failure(code: ToolFailureCode, message: str) -> ToolError:
    """Build a public failure without request data or exception text."""
    return ToolError(f"[{code}] {message}")


def operational_failure(error: MusicAssistantError) -> ToolError:
    """
    Build a public failure for a Music Assistant typed operational error.

    The code is derived from the error's translation key (or its class name when
    no key is set) and the message is Music Assistant's own error text.

    :param error: Typed operational error raised by a Music Assistant command.
    """
    raw_code = str(getattr(error, "translation_key", None) or "")
    if not raw_code:
        raw_code = re.sub(r"(?<!^)(?=[A-Z])", "_", type(error).__name__).lower()
    code = re.sub(r"[^a-z0-9_]+", "_", raw_code.strip().lower()).strip("_")
    message = str(error) or type(error).__name__
    return ToolError(f"[{code or 'execution_failed'}] {message}")
