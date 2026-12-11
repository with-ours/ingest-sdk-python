import os
import re
import logging
from typing import Mapping, Sequence, cast
from typing_extensions import override

# Names whose values never reach debug output, ignoring case, underscores and hyphens.
SENSITIVE_NAMES = frozenset(
    [
        "accesstoken",
        "apikey",
        "authorization",
        "clientsecret",
        "cookie",
        "password",
        "refreshtoken",
        "setcookie",
        "token",
        "xapikey",
    ]
)

from ..lib._httpx import httpx

logger: logging.Logger = logging.getLogger("ours_privacy")
httpx_logger: logging.Logger = logging.getLogger(httpx.__name__)

# A sensitive name in text, spelled with or without `_` and `-` between its letters,
# and not the tail of a longer name.
_NAME = (
    r"(?<![A-Za-z0-9_-])(?P<quote>[\"']?)(?:"
    + "|".join(
        "[-_]?".join(re.escape(char) for char in name) for name in sorted(SENSITIVE_NAMES, key=len, reverse=True)
    )
    + r")(?P=quote)"
)
_QUOTED_VALUE = r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"
# `key=value`, as in query strings and form bodies: the value ends at whitespace or a separator.
_ASSIGNED = re.compile(_NAME + r"(?P<sep>[ \t]*=[ \t]*)(?P<value>" + _QUOTED_VALUE + r"|[^\s&,;\"'<>]+)", re.IGNORECASE)
# `key: value` and `"key":"value"`: a bare value runs to the end of the line or a separator.
_LABELLED = re.compile(
    _NAME + r"(?P<sep>[ \t]*:[ \t]*)(?P<value>" + _QUOTED_VALUE + r"|[^\r\n&,;\"'<>}\]]+)", re.IGNORECASE
)


def _mask(match: "re.Match[str]") -> str:
    value = match.group("value")
    marker = value[0] + "***" + value[0] if value[0] in "\"'" else "***"
    return match.group(0)[: match.start("value") - match.start(0)] + marker


def redact_text(text: str) -> str:
    """Returns `text` with the values of sensitive `key=value`, `key: value` and `"key":"value"` pairs replaced."""
    if not SENSITIVE_NAMES:
        return text
    return _LABELLED.sub(_mask, _ASSIGNED.sub(_mask, text))


def redact_sensitive(value: object) -> object:
    """Returns a copy of `value` with sensitive values replaced, for debug output only."""
    if isinstance(value, Mapping):
        return {
            key: "***"
            if isinstance(key, str) and key.lower().replace("_", "").replace("-", "") in SENSITIVE_NAMES
            else redact_sensitive(item)
            for key, item in cast("Mapping[object, object]", value).items()
        }
    if isinstance(value, (list, tuple)):
        return [redact_sensitive(item) for item in cast("Sequence[object]", value)]
    if isinstance(value, str):
        return redact_text(value)
    return value


class SensitiveLogFilter(logging.Filter):
    """Redacts sensitive pairs in text arguments (such as URLs with a query) and tracebacks."""

    @override
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                redact_text(str(arg)) if isinstance(arg, str) or type(arg).__name__ == "URL" else arg
                for arg in record.args
            )
        if record.exc_info and not record.exc_text:
            record.exc_text = redact_text(logging.Formatter().formatException(record.exc_info))
        return True


sensitive_log_filter = SensitiveLogFilter()
logger.addFilter(sensitive_log_filter)
httpx_logger.addFilter(sensitive_log_filter)


def _basic_config() -> None:
    # e.g. [2023-10-05 14:12:26 - ours_privacy._base_client:818 - DEBUG] HTTP Request: POST http://127.0.0.1:4010/foo/bar "200 OK"
    logging.basicConfig(
        format="[%(asctime)s - %(name)s:%(lineno)d - %(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def setup_logging() -> None:
    env = os.environ.get("OURS_PRIVACY_LOG")
    if env == "debug":
        _basic_config()
        logger.setLevel(logging.DEBUG)
        httpx_logger.setLevel(logging.DEBUG)
    elif env == "info":
        _basic_config()
        logger.setLevel(logging.INFO)
        httpx_logger.setLevel(logging.INFO)
